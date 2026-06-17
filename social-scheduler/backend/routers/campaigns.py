import logging
from fastapi import APIRouter, Depends, HTTPException
from typing import List, Optional
import aiosqlite
from fastapi import APIRouter, Depends, HTTPException, status, Query

from database import get_db
from routers.brands import verify_api_key
from models.campaign import (
    CampaignGenerateRequest, CampaignBriefResponse,
    AccountManagerCreate, AccountManagerResponse,
    ClientMetaCreate, ClientMetaUpdate, ClientMetaResponse,
    ClientWithCampaigns, CampaignCreate, CampaignUpdate,
    CampaignResponse
)
from models.calendar import CalendarResponse
from services.campaign_service import CampaignService

logger = logging.getLogger(__name__)

router = APIRouter(
    dependencies=[Depends(verify_api_key)]
)

@router.post("/campaigns/generate", response_model=CalendarResponse, status_code=201)
async def generate_campaign(request: CampaignGenerateRequest, db: aiosqlite.Connection = Depends(get_db)):
    """Generate a multi-week campaign arc."""
    logger.info("Generating campaign for brand=%s", request.brand_id)
    service = CampaignService(db)
    return await service.generate_campaign(request)

@router.get("/campaigns/brand/{brand_id}", response_model=List[CampaignBriefResponse])
async def list_campaigns_for_brand(brand_id: str, db: aiosqlite.Connection = Depends(get_db)):
    """Get all active campaigns for a brand."""
    service = CampaignService(db)
    return await service.get_campaigns_for_brand(brand_id)

@router.post("/account-managers", response_model=AccountManagerResponse, status_code=status.HTTP_201_CREATED, summary="Create an account manager")
async def create_account_manager(
    payload: AccountManagerCreate,
    db: aiosqlite.Connection = Depends(get_db)
) -> AccountManagerResponse:
    service = CampaignService(db)
    return await service.create_account_manager(payload)

@router.get("/account-managers", response_model=List[AccountManagerResponse], summary="List active account managers")
async def get_account_managers(
    db: aiosqlite.Connection = Depends(get_db)
) -> List[AccountManagerResponse]:
    service = CampaignService(db)
    return await service.get_account_managers()

@router.post("/clients/{brand_id}/meta", response_model=ClientMetaResponse, summary="Create or update client metadata")
async def create_client_meta(
    brand_id: str,
    payload: ClientMetaCreate,
    db: aiosqlite.Connection = Depends(get_db)
) -> ClientMetaResponse:
    service = CampaignService(db)
    return await service.get_or_create_client_meta(brand_id, payload)

@router.get("/clients/{brand_id}/meta", response_model=ClientMetaResponse, summary="Get client metadata")
async def get_client_meta(
    brand_id: str,
    db: aiosqlite.Connection = Depends(get_db)
) -> ClientMetaResponse:
    service = CampaignService(db)
    return await service.get_client_meta(brand_id)

@router.put("/clients/{brand_id}/meta", response_model=ClientMetaResponse, summary="Update client metadata")
async def update_client_meta(
    brand_id: str,
    payload: ClientMetaUpdate,
    db: aiosqlite.Connection = Depends(get_db)
) -> ClientMetaResponse:
    service = CampaignService(db)
    return await service.update_client_meta(brand_id, payload)

@router.get("/clients", response_model=List[ClientWithCampaigns], summary="List all clients with their campaigns")
async def list_clients(
    client_status: Optional[str] = Query(None, alias="status", description="Filter by client status"),
    account_manager_id: Optional[str] = Query(None, description="Filter by account manager"),
    db: aiosqlite.Connection = Depends(get_db)
) -> List[ClientWithCampaigns]:
    service = CampaignService(db)
    return await service.list_clients(client_status, account_manager_id)

@router.post("/campaigns", response_model=CampaignResponse, status_code=status.HTTP_201_CREATED, summary="Create a new campaign")
async def create_campaign(
    payload: CampaignCreate,
    db: aiosqlite.Connection = Depends(get_db)
) -> CampaignResponse:
    service = CampaignService(db)
    return await service.create_campaign(payload)

@router.get("/campaigns/active", response_model=List[CampaignResponse], summary="List all active campaigns across agency")
async def list_active_campaigns(
    db: aiosqlite.Connection = Depends(get_db)
) -> List[CampaignResponse]:
    service = CampaignService(db)
    return await service.list_active_campaigns()

@router.get("/campaigns/{campaign_id}", response_model=CampaignResponse, summary="Get a specific campaign")
async def get_campaign(
    campaign_id: str,
    db: aiosqlite.Connection = Depends(get_db)
) -> CampaignResponse:
    service = CampaignService(db)
    return await service.get_campaign(campaign_id)

@router.put("/campaigns/{campaign_id}", response_model=CampaignResponse, summary="Update a campaign")
async def update_campaign(
    campaign_id: str,
    payload: CampaignUpdate,
    db: aiosqlite.Connection = Depends(get_db)
) -> CampaignResponse:
    service = CampaignService(db)
    return await service.update_campaign(campaign_id, payload)

@router.delete("/campaigns/{campaign_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Delete an empty campaign")
async def delete_campaign(
    campaign_id: str,
    db: aiosqlite.Connection = Depends(get_db)
) -> None:
    service = CampaignService(db)
    await service.delete_campaign(campaign_id)
    return None

@router.get("/campaigns/client/{brand_id}", response_model=List[CampaignResponse], summary="List campaigns for a client")
async def list_campaigns_for_client(
    brand_id: str,
    db: aiosqlite.Connection = Depends(get_db)
) -> List[CampaignResponse]:
    service = CampaignService(db)
    return await service.list_campaigns_for_client(brand_id)
