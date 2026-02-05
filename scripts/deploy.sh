#!/usr/bin/env bash
# Deploy Open SRE to AKS
#
# Usage:
#   ./scripts/deploy.sh              # Deploy using .env file
#   ./scripts/deploy.sh --dry-run    # Preview what would be applied
#   ./scripts/deploy.sh --delete     # Tear down the deployment
#
# Requires: kubectl, kustomize (or kubectl with kustomize support), docker
#
# Environment variables (loaded from .env or exported):
#   OPEN_SRE_LLM_API_KEY   - LiteLLM proxy API key (required)
#   OPEN_SRE_LLM_API_BASE  - LiteLLM proxy URL (optional, overrides configmap)
#   OPEN_SRE_DEFAULT_MODEL  - Default model (optional, overrides configmap)
#   OPEN_SRE_IMAGE          - Container image name (default: open-sre)
#   OPEN_SRE_REGISTRY       - Container registry (default: docker.io/seanteeling)
#   OPEN_SRE_OVERLAY        - Kustomize overlay (default: none, uses base)

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"
DEPLOY_DIR="$PROJECT_ROOT/deploy"

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

info()  { echo -e "${GREEN}[INFO]${NC} $*" >&2; }
warn()  { echo -e "${YELLOW}[WARN]${NC} $*" >&2; }
error() { echo -e "${RED}[ERROR]${NC} $*" >&2; }
die()   { error "$@"; exit 1; }

# Load .env file if it exists
load_env() {
    local env_file="$PROJECT_ROOT/.env"
    if [[ -f "$env_file" ]]; then
        info "Loading environment from $env_file"
        set -a
        # shellcheck disable=SC1090
        source "$env_file"
        set +a
    else
        warn "No .env file found at $env_file"
        warn "Set OPEN_SRE_LLM_API_KEY via environment or create .env from .env.example"
    fi
}

# Validate prerequisites
check_prereqs() {
    local missing=()
    command -v kubectl &>/dev/null || missing+=(kubectl)
    command -v docker  &>/dev/null || missing+=(docker)
    if (( ${#missing[@]} > 0 )); then
        die "Missing required tools: ${missing[*]}"
    fi

    # Verify kubectl can reach the cluster
    if ! kubectl cluster-info &>/dev/null; then
        die "Cannot connect to Kubernetes cluster. Check your kubeconfig."
    fi

    if [[ -z "${OPEN_SRE_LLM_API_KEY:-}" ]]; then
        die "OPEN_SRE_LLM_API_KEY is not set. Create a .env file or export it."
    fi
}

# Build and push container image
build_image() {
    local registry="${OPEN_SRE_REGISTRY:-docker.io/seanteeling}"
    local name="${OPEN_SRE_IMAGE:-open-sre}"
    # Generate unique tag: git short SHA + timestamp
    local version
    version="$(date +%Y%m%d%H%M%S)"
    if git -C "$PROJECT_ROOT" rev-parse --short HEAD &>/dev/null; then
        version="$(git -C "$PROJECT_ROOT" rev-parse --short HEAD)-${version}"
    fi
    local tag="${registry}/${name}:${version}"

    info "Building image: $tag (linux/amd64)"
    docker buildx build --platform linux/amd64 -t "$tag" --load "$PROJECT_ROOT" >&2

    info "Pushing image to $registry..."
    docker push "$tag" >&2

    echo "$tag"
}

# Create the K8s secret from env var (not from the YAML placeholder)
apply_secret() {
    local namespace="${1:-open-sre}"
    local dry_run="${2:-none}"

    info "Creating secret open-sre-secrets in namespace $namespace"
    kubectl create secret generic open-sre-secrets \
        --namespace="$namespace" \
        --from-literal="llm-api-key=${OPEN_SRE_LLM_API_KEY}" \
        --dry-run=client -o yaml | kubectl apply --dry-run="$dry_run" -f -
}

# Apply kustomize manifests
apply_manifests() {
    local dry_run="${1:-none}"
    local overlay="${OPEN_SRE_OVERLAY:-}"
    local kustomize_dir="$DEPLOY_DIR/base"

    if [[ -n "$overlay" && -d "$DEPLOY_DIR/overlays/$overlay" ]]; then
        kustomize_dir="$DEPLOY_DIR/overlays/$overlay"
        info "Using overlay: $overlay"
    else
        info "Using base manifests"
    fi

    # Apply namespace + RBAC + configmap + service + deployment (skip secret.yaml — we handle it separately)
    info "Applying manifests from $kustomize_dir"
    kubectl apply --dry-run="$dry_run" -k "$kustomize_dir"
}

# Main deploy flow
deploy() {
    local dry_run="none"
    local delete=false

    for arg in "$@"; do
        case "$arg" in
            --dry-run) dry_run="client" ;;
            --delete)  delete=true ;;
            --help|-h)
                echo "Usage: $0 [--dry-run] [--delete]"
                exit 0
                ;;
        esac
    done

    load_env

    if $delete; then
        warn "Deleting Open SRE deployment..."
        kubectl delete namespace open-sre --ignore-not-found
        info "Done."
        return
    fi

    check_prereqs

    info "=== Deploying Open SRE to AKS ==="
    echo ""

    # 1. Build image
    local image
    image=$(build_image)
    echo ""

    # 2. Ensure namespace exists first (kustomize applies all at once, 
    #    but namespace must exist before namespaced resources)
    if [[ "$dry_run" == "none" ]]; then
        kubectl apply -f "$DEPLOY_DIR/base/namespace.yaml"
    fi

    # 3. Apply manifests (namespace, RBAC, configmap, deployment, service)
    apply_manifests "$dry_run"
    echo ""

    # 4. Create secret from .env (overwrites the placeholder in secret.yaml)
    apply_secret "open-sre" "$dry_run"
    echo ""

    # 5. Optionally patch configmap if env overrides are set
    if [[ -n "${OPEN_SRE_LLM_API_BASE:-}" ]]; then
        info "Patching configmap with OPEN_SRE_LLM_API_BASE=$OPEN_SRE_LLM_API_BASE"
        kubectl patch configmap open-sre-config -n open-sre \
            --type merge -p "{\"data\":{\"llm-api-base\":\"$OPEN_SRE_LLM_API_BASE\"}}" \
            --dry-run="$dry_run" 2>/dev/null || true
    fi
    if [[ -n "${OPEN_SRE_DEFAULT_MODEL:-}" ]]; then
        info "Patching configmap with OPEN_SRE_DEFAULT_MODEL=$OPEN_SRE_DEFAULT_MODEL"
        kubectl patch configmap open-sre-config -n open-sre \
            --type merge -p "{\"data\":{\"default-model\":\"$OPEN_SRE_DEFAULT_MODEL\"}}" \
            --dry-run="$dry_run" 2>/dev/null || true
    fi

    # 6. Update image in deployment
    info "Updating deployment image to $image"
    kubectl set image deployment/open-sre open-sre="$image" -n open-sre \
        --dry-run="$dry_run" 2>/dev/null || true

    echo ""
    if [[ "$dry_run" == "none" ]]; then
        info "=== Deployment complete ==="
        info "Waiting for rollout..."
        kubectl rollout status deployment/open-sre -n open-sre --timeout=120s || true
        echo ""
        info "Pod status:"
        kubectl get pods -n open-sre
        echo ""
        info "To access the UI, run:"
        echo "  kubectl port-forward -n open-sre svc/open-sre 8080:8080"
        echo "  open http://localhost:8080"
    else
        info "=== Dry run complete — no changes applied ==="
    fi
}

deploy "$@"
