"""Type mappers between domain types and proto types."""

from open_sre.core.types import (
    AgentEvent,
    AgentRequest,
    RiskLevel,
    SuggestedCommand,
    TextContent,
    ToolInvocation,
)
from open_sre.proto.sre.v1.agent_pb2 import ChatRequest, ChatResponse
from open_sre.proto.sre.v1.types_pb2 import (
    RISK_LEVEL_HIGH,
    RISK_LEVEL_LOW,
    RISK_LEVEL_MEDIUM,
    RISK_LEVEL_UNSPECIFIED,
)
from open_sre.proto.sre.v1.types_pb2 import SuggestedCommand as SuggestedCommandProto
from open_sre.proto.sre.v1.types_pb2 import ToolInvocation as ToolInvocationProto


def to_agent_request(proto: ChatRequest) -> AgentRequest:
    """
    Convert a ChatRequest proto to domain AgentRequest.

    Args:
        proto: The protobuf ChatRequest message

    Returns:
        Domain AgentRequest object
    """
    return AgentRequest(
        message=proto.message,
        session_id=proto.session_id if proto.HasField("session_id") else None,
    )


def _risk_level_to_proto(risk_level: RiskLevel) -> int:
    """Map domain RiskLevel to proto enum value."""
    match risk_level:
        case RiskLevel.LOW:
            return RISK_LEVEL_LOW
        case RiskLevel.MEDIUM:
            return RISK_LEVEL_MEDIUM
        case RiskLevel.HIGH:
            return RISK_LEVEL_HIGH
        case _:
            return RISK_LEVEL_UNSPECIFIED


def to_chat_response(event: AgentEvent) -> ChatResponse:
    """
    Convert a domain AgentEvent to ChatResponse proto.

    Args:
        event: The domain event (TextContent, ToolInvocation, or SuggestedCommand)

    Returns:
        Protobuf ChatResponse message
    """
    match event:
        case TextContent(text=text):
            return ChatResponse(text=text)

        case ToolInvocation(tool_name=name, input=inp, output=out):
            return ChatResponse(
                tool_invocation=ToolInvocationProto(
                    tool_name=name,
                    input=inp,
                    output=out,
                )
            )

        case SuggestedCommand(command=cmd, explanation=exp, risk_level=risk):
            return ChatResponse(
                suggested_command=SuggestedCommandProto(
                    command=cmd,
                    explanation=exp,
                    risk_level=_risk_level_to_proto(risk),
                )
            )

        case _:
            # Should never happen with proper typing
            raise TypeError(f"Unknown event type: {type(event)}")
