#!/usr/bin/env python3
"""
Open SRE CLI - Interactive chat with the SRE agent.

Usage:
    python -m open_sre.cli "Why is my pod crashing?"
    python -m open_sre.cli --interactive
"""

import argparse
import sys

from open_sre.sdk import (
    OpenSREClient,
    TextEvent,
    ToolInvocationEvent,
    SuggestedCommandEvent,
    RiskLevel,
)


# ANSI colors
class Colors:
    RESET = "\033[0m"
    BOLD = "\033[1m"
    DIM = "\033[2m"
    CYAN = "\033[36m"
    YELLOW = "\033[33m"
    GREEN = "\033[32m"
    RED = "\033[31m"
    MAGENTA = "\033[35m"


def print_event(event, show_tools: bool = True):
    """Print an agent event with formatting."""
    if isinstance(event, TextEvent):
        print(event.text, end="", flush=True)
    
    elif isinstance(event, ToolInvocationEvent) and show_tools:
        print(f"\n{Colors.YELLOW}{Colors.BOLD}🔧 {event.tool_name}{Colors.RESET}")
        print(f"{Colors.DIM}   Input: {event.input}{Colors.RESET}")
        if event.output:
            # Truncate long outputs
            output = event.output
            if len(output) > 500:
                output = output[:500] + "..."
            print(f"{Colors.DIM}   Output: {output}{Colors.RESET}")
        print()
    
    elif isinstance(event, SuggestedCommandEvent):
        risk_color = {
            RiskLevel.LOW: Colors.GREEN,
            RiskLevel.MEDIUM: Colors.YELLOW,
            RiskLevel.HIGH: Colors.RED,
        }.get(event.risk_level, Colors.CYAN)
        
        print(f"\n{Colors.MAGENTA}{Colors.BOLD}💡 Suggested Command{Colors.RESET}")
        print(f"   {risk_color}[{event.risk_level.name}]{Colors.RESET}")
        print(f"   {Colors.CYAN}{Colors.BOLD}{event.command}{Colors.RESET}")
        print(f"   {Colors.DIM}{event.explanation}{Colors.RESET}")
        print()


def run_chat(client: OpenSREClient, message: str, show_tools: bool = True):
    """Run a single chat and print results."""
    print(f"\n{Colors.CYAN}You:{Colors.RESET} {message}\n")
    print(f"{Colors.GREEN}Agent:{Colors.RESET} ", end="")
    
    try:
        for event in client.chat(message):
            print_event(event, show_tools)
        print()  # Final newline
    except Exception as e:
        print(f"\n{Colors.RED}Error: {e}{Colors.RESET}")
        return False
    return True


def interactive_mode(client: OpenSREClient, show_tools: bool = True):
    """Run in interactive REPL mode."""
    print(f"{Colors.CYAN}{Colors.BOLD}Open SRE Agent - Interactive Mode{Colors.RESET}")
    print(f"{Colors.DIM}Type 'exit' or 'quit' to leave, 'clear' to reset session{Colors.RESET}\n")
    
    while True:
        try:
            message = input(f"{Colors.CYAN}You:{Colors.RESET} ").strip()
        except (EOFError, KeyboardInterrupt):
            print(f"\n{Colors.DIM}Goodbye!{Colors.RESET}")
            break
        
        if not message:
            continue
        if message.lower() in ("exit", "quit", "q"):
            print(f"{Colors.DIM}Goodbye!{Colors.RESET}")
            break
        if message.lower() == "clear":
            client._session_id = None
            print(f"{Colors.DIM}Session cleared.{Colors.RESET}\n")
            continue
        
        print(f"{Colors.GREEN}Agent:{Colors.RESET} ", end="")
        try:
            for event in client.chat(message):
                print_event(event, show_tools)
            print()
        except Exception as e:
            print(f"\n{Colors.RED}Error: {e}{Colors.RESET}\n")


def main():
    parser = argparse.ArgumentParser(
        description="Chat with the Open SRE Agent",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  %(prog)s "Why is my pod crashing?"
  %(prog)s --interactive
  %(prog)s -u http://my-server:8080 "List all failing pods"
        """,
    )
    parser.add_argument(
        "message",
        nargs="?",
        help="Message to send to the agent (omit for interactive mode)",
    )
    parser.add_argument(
        "-i", "--interactive",
        action="store_true",
        help="Run in interactive mode",
    )
    parser.add_argument(
        "-u", "--url",
        default="http://localhost:8080",
        help="Server URL (default: http://localhost:8080)",
    )
    parser.add_argument(
        "--no-tools",
        action="store_true",
        help="Hide tool invocation details",
    )
    parser.add_argument(
        "--list-agents",
        action="store_true",
        help="List available agents and exit",
    )

    args = parser.parse_args()
    
    client = OpenSREClient(args.url)
    
    # Health check
    if not client.health_check():
        print(f"{Colors.RED}Error: Cannot connect to server at {args.url}{Colors.RESET}")
        print(f"{Colors.DIM}Make sure the server is running with: docker-compose up{Colors.RESET}")
        sys.exit(1)
    
    if args.list_agents:
        agents = client.list_agents()
        print(f"{Colors.BOLD}Available agents:{Colors.RESET}")
        for agent in agents:
            print(f"  - {agent}")
        sys.exit(0)
    
    show_tools = not args.no_tools
    
    if args.interactive or not args.message:
        interactive_mode(client, show_tools)
    else:
        success = run_chat(client, args.message, show_tools)
        sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()
