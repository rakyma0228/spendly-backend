from datetime import date
from decimal import Decimal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import func, select, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Transaction
from app.schemas import (
    TransactionCreate,
    TransactionRead,
    TransactionSummary,
    TransactionType,
    TransactionUpdate,
)

router = APIRouter(prefix="/api", tags=["transactions"])


@router.get("/health", tags=["health"])
def health(db: Session = Depends(get_db)) -> dict[str, str]:
    db.execute(text("SELECT 1"))
    return {"status": "ok", "database": "ok"}


@router.get("/transactions", response_model=list[TransactionRead])
def list_transactions(
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=100),
    transaction_date: date | None = Query(default=None, alias="date"),
    transaction_type: TransactionType | None = Query(default=None, alias="type"),
    category: str | None = Query(default=None, min_length=1, max_length=50),
    db: Session = Depends(get_db),
) -> list[Transaction]:
    statement = select(Transaction)
    if transaction_date is not None:
        statement = statement.where(Transaction.date == transaction_date)
    if transaction_type is not None:
        statement = statement.where(Transaction.type == transaction_type)
    if category is not None:
        statement = statement.where(Transaction.category == category.strip())
    statement = statement.order_by(
        Transaction.date.desc(), Transaction.created_at.desc()
    ).offset(offset).limit(limit)
    return list(db.scalars(statement).all())


@router.get("/transactions/summary", response_model=TransactionSummary)
def transaction_summary(
    transaction_date: date | None = Query(default=None, alias="date"),
    db: Session = Depends(get_db),
) -> TransactionSummary:
    totals_query = select(Transaction.type, func.sum(Transaction.amount)).group_by(
        Transaction.type
    )
    count_query = select(func.count()).select_from(Transaction)
    if transaction_date is not None:
        condition = Transaction.date == transaction_date
        totals_query = totals_query.where(condition)
        count_query = count_query.where(condition)

    rows = db.execute(totals_query).all()
    totals = {"income": Decimal("0.00"), "expense": Decimal("0.00")}
    for transaction_type, amount in rows:
        totals[transaction_type] = amount or Decimal("0.00")

    income = totals["income"]
    expenses = totals["expense"]
    return TransactionSummary(
        income=income,
        expenses=expenses,
        balance=income - expenses,
        transactionCount=db.scalar(count_query) or 0,
    )


@router.get("/transactions/{transaction_id}", response_model=TransactionRead)
def get_transaction(transaction_id: UUID, db: Session = Depends(get_db)) -> Transaction:
    transaction = db.get(Transaction, transaction_id)
    if transaction is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Transaction not found")
    return transaction


@router.post(
    "/transactions",
    response_model=TransactionRead,
    status_code=status.HTTP_201_CREATED,
)
def create_transaction(payload: TransactionCreate, db: Session = Depends(get_db)) -> Transaction:
    transaction = Transaction(**payload.model_dump())
    db.add(transaction)
    db.commit()
    db.refresh(transaction)
    return transaction


@router.put("/transactions/{transaction_id}", response_model=TransactionRead)
def update_transaction(
    transaction_id: UUID,
    payload: TransactionUpdate,
    db: Session = Depends(get_db),
) -> Transaction:
    transaction = db.get(Transaction, transaction_id)
    if transaction is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Transaction not found")

    for field, value in payload.model_dump().items():
        setattr(transaction, field, value)
    db.commit()
    db.refresh(transaction)
    return transaction


@router.delete("/transactions/{transaction_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_transaction(transaction_id: UUID, db: Session = Depends(get_db)) -> Response:
    transaction = db.get(Transaction, transaction_id)
    if transaction is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Transaction not found")

    db.delete(transaction)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
