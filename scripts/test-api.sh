#!/usr/bin/env bash
# Test the Open SRE API

set -euo pipefail

BASE_URL="${1:-http://localhost:8080}"

echo "=== Testing Open SRE API at $BASE_URL ==="
echo

# Health check
echo "1. Health check..."
curl -s "$BASE_URL/health" | jq .
echo

# List agents
echo "2. List agents..."
curl -s "$BASE_URL/sre.v1.AgentService/ListAgents" \
  -H "Content-Type: application/json" \
  -d '{}' | jq .
echo

# Chat (streaming) - simple query
echo "3. Chat with agent (streaming)..."
echo "   Sending: 'What pods are running in kube-system namespace?'"
echo "   Response:"
curl -s "$BASE_URL/sre.v1.AgentService/Chat" \
  -H "Content-Type: application/json" \
  -d '{"message": "What pods are running in kube-system namespace?"}' \
  --no-buffer
echo
echo

echo "=== Tests complete ==="
