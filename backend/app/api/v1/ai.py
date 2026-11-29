"""Protected routes for Aervana's context-aware AI assistant & chat persistence."""

from typing import List

from fastapi import APIRouter, Depends, Query, status
from pymongo.database import Database

from app.core.config import Settings, get_settings
from app.core.database import get_db
from app.core.rate_limit import enforce_ai_rate_limit
from app.core.security import get_current_user
from app.models.ai import (
    ChatPromptRequest,
    ChatTurnResponse,
    ConversationCreateRequest,
    ConversationDetailResponse,
    ConversationRenameRequest,
    ConversationSummaryItem,
    SuggestedQuestionsResponse,
)
from app.services.ai_service import (
    create_conversation,
    delete_conversation,
    get_contextual_suggestions,
    get_conversation_detail,
    handle_chat_turn,
    list_conversations,
    rename_conversation,
)

router = APIRouter(prefix="/ai", tags=["AI Assistant"])


@router.get(
    "/suggestions",
    response_model=SuggestedQuestionsResponse,
    summary="Get context-aware starter prompts and environmental highlights",
)
async def read_ai_suggestions(
    current_user: dict = Depends(get_current_user),
    db: Database = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> SuggestedQuestionsResponse:
    """Return tailored starter prompts and current environmental context summary."""
    return await get_contextual_suggestions(db=db, settings=settings, current_user=current_user)


@router.get(
    "/conversations",
    response_model=List[ConversationSummaryItem],
    summary="List authenticated user's saved AI assistant conversations",
)
async def read_conversations(
    limit: int = Query(default=25, ge=1, le=50),
    current_user: dict = Depends(get_current_user),
    db: Database = Depends(get_db),
) -> List[ConversationSummaryItem]:
    """List saved assistant threads for the authenticated user."""
    return list_conversations(db=db, user_id=str(current_user["id"]), limit=limit)


@router.post(
    "/conversations",
    response_model=ConversationDetailResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Start a new persistent AI assistant conversation thread",
)
async def start_new_conversation(
    payload: ConversationCreateRequest = ConversationCreateRequest(),
    current_user: dict = Depends(get_current_user),
    db: Database = Depends(get_db),
) -> ConversationDetailResponse:
    """Create a persistent empty AI conversation thread."""
    return create_conversation(db=db, current_user=current_user, title=payload.title)


@router.get(
    "/conversations/{conversation_id}",
    response_model=ConversationDetailResponse,
    summary="Get messages and metadata for one conversation",
)
async def read_one_conversation(
    conversation_id: str,
    current_user: dict = Depends(get_current_user),
    db: Database = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ConversationDetailResponse:
    """Fetch messages and live suggestions for one owned conversation."""
    return await get_conversation_detail(
        db=db,
        settings=settings,
        current_user=current_user,
        conversation_id=conversation_id,
    )


@router.patch(
    "/conversations/{conversation_id}",
    response_model=ConversationDetailResponse,
    summary="Rename a saved AI conversation thread",
)
async def patch_conversation_title(
    conversation_id: str,
    payload: ConversationRenameRequest,
    current_user: dict = Depends(get_current_user),
    db: Database = Depends(get_db),
) -> ConversationDetailResponse:
    """Rename a saved AI conversation thread after verifying ownership."""
    return rename_conversation(
        db=db,
        user_id=str(current_user["id"]),
        conversation_id=conversation_id,
        new_title=payload.title,
    )


@router.delete(
    "/conversations/{conversation_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a saved AI conversation thread",
)
async def remove_conversation(
    conversation_id: str,
    current_user: dict = Depends(get_current_user),
    db: Database = Depends(get_db),
) -> None:
    """Delete an owned AI conversation thread."""
    delete_conversation(
        db=db,
        user_id=str(current_user["id"]),
        conversation_id=conversation_id,
    )


@router.post(
    "/chat",
    response_model=ChatTurnResponse,
    dependencies=[Depends(enforce_ai_rate_limit)],
    summary="Send a prompt to Aervana's context-aware AI assistant and persist the exchange",
)
async def post_ai_chat_turn(
    payload: ChatPromptRequest,
    current_user: dict = Depends(get_current_user),
    db: Database = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ChatTurnResponse:
    """Handle one grounded AI assistant turn with safety guardrails and persistence."""
    return await handle_chat_turn(
        db=db,
        settings=settings,
        current_user=current_user,
        payload=payload,
    )
