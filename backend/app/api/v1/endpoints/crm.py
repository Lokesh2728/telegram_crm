"""CRM Leads, Contacts & Direct Outreach API Endpoints (Phase 7)."""

from typing import Optional
from fastapi import APIRouter, Body, Depends, Path, Query, status

from app.dependencies.crm import get_crm_service
from app.dependencies.pagination import PaginationParams, get_pagination
from app.schemas.common import ApiResponse
from app.schemas.crm import (
    CrmContactItem,
    CrmContactListResponse,
    CrmContactUpdateRequest,
    CrmImportFromRequestsResponse,
    CrmOutreachHistoryResponse,
    CrmOutreachMessageItem,
    CrmSendMessageRequest,
)
from app.services.crm_service import CrmService

router = APIRouter(prefix="/crm", tags=["Telegram CRM Contacts & Outreach"])


@router.post(
    "/contacts/import-from-requests",
    response_model=ApiResponse[CrmImportFromRequestsResponse],
    status_code=status.HTTP_200_OK,
    summary="Import Join Requesters into CRM Contacts",
    description="Transforms all pending and approved join requesters from a channel into persistent CRM contacts with lifecycle tracking.",
)
async def import_contacts_from_requests(
    channel_id: int = Query(..., description="Internal channel database ID"),
    service: CrmService = Depends(get_crm_service),
) -> ApiResponse[CrmImportFromRequestsResponse]:
    """Import join requesters into CRM."""
    data = await service.import_leads_from_requests(channel_id=channel_id)
    return ApiResponse[CrmImportFromRequestsResponse](
        success=True,
        message=f"Successfully imported {data.total_imported} contacts into CRM.",
        data=data,
    )


@router.get(
    "/contacts",
    response_model=ApiResponse[CrmContactListResponse],
    status_code=status.HTTP_200_OK,
    summary="List CRM Contacts",
    description="Returns dynamically paginated CRM contacts (default: 20 per page) with search and lifecycle filtering.",
)
async def list_crm_contacts(
    stage: Optional[str] = Query(None, alias="stage", description="Filter by lifecycle stage"),
    search: Optional[str] = Query(None, description="Search by name or username"),
    channel_id: Optional[int] = Query(None, description="Filter by associated channel ID"),
    start_date: Optional[str] = Query(None, description="YYYY-MM-DD start date (IST)"),
    end_date: Optional[str] = Query(None, description="YYYY-MM-DD end date (IST)"),
    pagination: PaginationParams = Depends(get_pagination),
    service: CrmService = Depends(get_crm_service),
) -> ApiResponse[CrmContactListResponse]:
    """List CRM contacts with dynamic pagination."""
    data = await service.list_contacts(
        lifecycle_stage=stage,
        search=search,
        channel_id=channel_id,
        start_date=start_date,
        end_date=end_date,
        skip=pagination.offset,
        limit=pagination.limit,
        page=pagination.page,
    )
    return ApiResponse[CrmContactListResponse](
        success=True,
        message="CRM contacts retrieved successfully.",
        data=data,
    )


@router.get(
    "/contacts/{telegram_user_id}",
    response_model=ApiResponse[CrmContactItem],
    status_code=status.HTTP_200_OK,
    summary="Get Contact Details",
    description="Retrieves a single contact profile by Telegram User ID.",
)
async def get_crm_contact(
    telegram_user_id: int = Path(..., description="Telegram MTProto User ID"),
    service: CrmService = Depends(get_crm_service),
) -> ApiResponse[CrmContactItem]:
    """Get single CRM contact."""
    data = await service.get_contact(telegram_user_id=telegram_user_id)
    return ApiResponse[CrmContactItem](
        success=True,
        message="Contact profile retrieved successfully.",
        data=data,
    )


@router.patch(
    "/contacts/{telegram_user_id}",
    response_model=ApiResponse[CrmContactItem],
    status_code=status.HTTP_200_OK,
    summary="Update Contact Lifecycle, Tags & Notes",
    description="Modifies a contact's lifecycle stage (e.g. promote to VIP), marketing tags, and sales notes.",
)
async def update_crm_contact(
    telegram_user_id: int = Path(..., description="Telegram MTProto User ID"),
    payload: CrmContactUpdateRequest = Body(...),
    service: CrmService = Depends(get_crm_service),
) -> ApiResponse[CrmContactItem]:
    """Update CRM contact details."""
    data = await service.update_contact(
        telegram_user_id=telegram_user_id,
        update_data=payload,
    )
    return ApiResponse[CrmContactItem](
        success=True,
        message="Contact profile updated successfully.",
        data=data,
    )


@router.post(
    "/contacts/{telegram_user_id}/send-message",
    response_model=ApiResponse[CrmOutreachMessageItem],
    status_code=status.HTTP_200_OK,
    summary="Send Direct Message (Outreach) via Telegram",
    description="Sends an outreach message directly to the contact via Telegram MTProto and records it in CRM communication history.",
)
async def send_direct_message(
    telegram_user_id: int = Path(..., description="Telegram MTProto User ID"),
    payload: CrmSendMessageRequest = Body(...),
    service: CrmService = Depends(get_crm_service),
) -> ApiResponse[CrmOutreachMessageItem]:
    """Send outreach message."""
    data = await service.send_outreach_message(
        telegram_user_id=telegram_user_id,
        message_text=payload.message_text,
        phone_number=payload.phone_number,
    )
    return ApiResponse[CrmOutreachMessageItem](
        success=True,
        message=f"Outreach message sent successfully to user {telegram_user_id}.",
        data=data,
    )


@router.get(
    "/contacts/{telegram_user_id}/messages",
    response_model=ApiResponse[CrmOutreachHistoryResponse],
    status_code=status.HTTP_200_OK,
    summary="Get Contact Outreach History",
    description="Returns all recorded outreach messages sent to this contact.",
)
async def get_outreach_messages(
    telegram_user_id: int = Path(..., description="Telegram MTProto User ID"),
    service: CrmService = Depends(get_crm_service),
) -> ApiResponse[CrmOutreachHistoryResponse]:
    """Get outreach history."""
    data = await service.get_outreach_history(telegram_user_id=telegram_user_id)
    return ApiResponse[CrmOutreachHistoryResponse](
        success=True,
        message="Outreach history retrieved successfully.",
        data=data,
    )

