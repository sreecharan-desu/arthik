"""PayU hash verification and payment callback / webhook handling (mocked, no network)."""

import hashlib
import os
from datetime import datetime
from unittest.mock import patch

import models
from routers.payment import verify_payu_hash


SALT = os.environ.get("PAYU_MERCHANT_SALT", "test-merchant-salt")
KEY = os.environ.get("PAYU_MERCHANT_KEY", "test-merchant-key")


def _build_response_hash(
    *,
    status: str,
    txnid: str,
    amount: str,
    productinfo: str,
    firstname: str,
    email: str,
    udf1: str,
    key: str = KEY,
    salt: str = SALT,
) -> str:
    # Same reversed sequence used by verify_payu_hash
    hash_vars_seq = [
        salt,
        status,
        "",
        "",
        "",
        "",
        "",
        "",
        "",
        "",
        "",
        udf1,
        email,
        firstname,
        productinfo,
        amount,
        txnid,
        key,
    ]
    return hashlib.sha512("|".join(hash_vars_seq).encode()).hexdigest()


def test_verify_payu_hash_accepts_valid_hash():
    form = {
        "status": "success",
        "txnid": "TXN_1_123",
        "amount": "100.00",
        "productinfo": "Test Hotel",
        "firstname": "Guest",
        "email": "guest@example.com",
        "udf1": "42",
        "key": KEY,
    }
    form["hash"] = _build_response_hash(**{k: form[k] for k in (
        "status", "txnid", "amount", "productinfo", "firstname", "email", "udf1"
    )})
    assert verify_payu_hash(form, SALT) is True


def test_verify_payu_hash_rejects_tampered_hash():
    form = {
        "status": "success",
        "txnid": "TXN_1_123",
        "amount": "100.00",
        "productinfo": "Test Hotel",
        "firstname": "Guest",
        "email": "guest@example.com",
        "udf1": "42",
        "key": KEY,
        "hash": "deadbeef" * 8,
    }
    assert verify_payu_hash(form, SALT) is False


def _seed_pending_booking(db):
    user = models.Users(
        email="payer@example.com",
        username="payer",
        first_name="Payer",
        hashed_password="pw",
        role="guest",
    )
    db.add(user)
    db.flush()
    provider = models.LocalProvider(name="Prov", city="Delhi")
    db.add(provider)
    db.flush()
    service = models.Service(
        provider_id=provider.id,
        name="Pay Hotel",
        type="HOTEL",
        price=250.0,
        is_available=True,
        location="Delhi",
        rating=4.0,
    )
    db.add(service)
    db.flush()
    booking = models.Booking(
        user_id=user.id,
        service_id=service.id,
        status="PENDING",
        booking_datetime=datetime(2026, 7, 1, 14, 0, 0),
        amount=250.0,
        payment_id="TXN_pending_1",
    )
    db.add(booking)
    db.commit()
    return booking, user


def test_success_callback_confirms_booking(client, db_session):
    booking, user = _seed_pending_booking(db_session)
    amount = f"{booking.amount:.2f}"
    form = {
        "status": "success",
        "txnid": booking.payment_id,
        "amount": amount,
        "productinfo": "Pay Hotel",
        "firstname": user.first_name,
        "email": user.email,
        "udf1": str(booking.id),
        "key": KEY,
    }
    form["hash"] = _build_response_hash(
        status=form["status"],
        txnid=form["txnid"],
        amount=form["amount"],
        productinfo=form["productinfo"],
        firstname=form["firstname"],
        email=form["email"],
        udf1=form["udf1"],
    )

    with patch("routers.payment.generate_invoice_pdf") as mock_pdf:
        mock_pdf.return_value = None
        resp = client.post(
            "/payment/callback/success",
            data=form,
            follow_redirects=False,
        )

    assert resp.status_code == 303
    assert "/payment/success" in resp.headers["location"]
    db_session.refresh(booking)
    assert booking.status == "CONFIRMED"


def test_success_callback_rejects_bad_hash(client, db_session):
    booking, user = _seed_pending_booking(db_session)
    form = {
        "status": "success",
        "txnid": booking.payment_id,
        "amount": "250.00",
        "productinfo": "Pay Hotel",
        "firstname": user.first_name,
        "email": user.email,
        "udf1": str(booking.id),
        "key": KEY,
        "hash": "0" * 128,
    }
    resp = client.post(
        "/payment/callback/success",
        data=form,
        follow_redirects=False,
    )
    assert resp.status_code == 303
    assert "hash_mismatch" in resp.headers["location"] or "failure" in resp.headers["location"]
    db_session.refresh(booking)
    assert booking.status == "PENDING"


def test_failure_callback_marks_booking_failed(client, db_session):
    booking, _user = _seed_pending_booking(db_session)
    form = {
        "txnid": booking.payment_id,
        "udf1": str(booking.id),
        "error_Message": "User cancelled",
    }
    resp = client.post(
        "/payment/callback/failure",
        data=form,
        follow_redirects=False,
    )
    assert resp.status_code == 303
    assert "/payment/failure" in resp.headers["location"]
    db_session.refresh(booking)
    assert booking.status == "FAILED"


def test_initiate_payment_returns_hash(client):
    resp = client.post(
        "/payment/initiate",
        json={
            "amount": 99.5,
            "email": "a@b.com",
            "name": "Ada",
            "phone": "9999999999",
            "orderId": "order-1",
        },
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["key"] == KEY
    assert body["hash"]
    assert body["amount"] == "99.50"
