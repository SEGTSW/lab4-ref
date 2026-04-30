

from __future__ import annotations
from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import date
from typing import Optional


@dataclass
class RentalOrder:
    car_id: int
    customer_id: int
    start_date: date
    end_date: date
    daily_rate: float

    # optional
    has_insurance: bool = False
    has_gps: bool = False
    has_child_seat: bool = False
    promo_code: str = ""
    notes: str = ""

    @property
    def days(self) -> int:
        return (self.end_date - self.start_date).days

    @property
    def total_price(self) -> float:
        base = self.days * self.daily_rate
        extras = (
                         10 * self.has_insurance +
                         5 * self.has_gps +
                         7 * self.has_child_seat
                 ) * self.days
        discount = 0.10 * base if self.promo_code else 0
        return base + extras - discount


class RentalBuilder:
    def __init__(self) -> None:
        self._reset()

    def _reset(self) -> None:
        self._car_id: Optional[int] = None
        self._customer_id: Optional[int] = None
        self._start_date: Optional[date] = None
        self._end_date: Optional[date] = None
        self._daily_rate: float = 0.0

        self._has_insurance = False
        self._has_gps = False
        self._has_child_seat = False
        self._promo_code = ""
        self._notes = ""

    # required
    def set_car(self, car_id: int, daily_rate: float) -> "RentalBuilder":
        self._car_id = car_id
        self._daily_rate = daily_rate
        return self

    def set_customer(self, customer_id: int) -> "RentalBuilder":
        self._customer_id = customer_id
        return self

    def set_dates(self, start: date, end: date) -> "RentalBuilder":
        self._start_date = start
        self._end_date = end
        return self

    # optional
    def add_insurance(self) -> "RentalBuilder":
        self._has_insurance = True
        return self

    def add_gps(self) -> "RentalBuilder":
        self._has_gps = True
        return self

    def add_child_seat(self) -> "RentalBuilder":
        self._has_child_seat = True
        return self

    def set_promo(self, code: str) -> "RentalBuilder":
        self._promo_code = code
        return self

    def set_notes(self, notes: str) -> "RentalBuilder":
        self._notes = notes
        return self

    def build(self) -> RentalOrder:
        if None in (self._car_id, self._customer_id, self._start_date, self._end_date):
            raise ValueError("Car, customer and dates are required")

        order = RentalOrder(
            car_id=self._car_id,
            customer_id=self._customer_id,
            start_date=self._start_date,
            end_date=self._end_date,
            daily_rate=self._daily_rate,
            has_insurance=self._has_insurance,
            has_gps=self._has_gps,
            has_child_seat=self._has_child_seat,
            promo_code=self._promo_code,
            notes=self._notes,
        )

        self._reset()
        return order


# =============================================================================
# Adapter (Structural)
# =============================================================================

class PaymentGateway(ABC):
    @abstractmethod
    def charge(self, amount_uah: float, description: str) -> bool:
        pass

    @abstractmethod
    def refund(self, amount_uah: float) -> bool:
        pass


class StripeAPI:
    UAH_TO_USD = 0.025

    def make_payment(self, usd_amount: float, meta: str) -> str:
        print(f"[Stripe] Charged ${usd_amount:.2f} | meta: {meta}")
        return "txn_ok_12345"

    def reverse_payment(self, usd_amount: float) -> bool:
        print(f"[Stripe] Refunded ${usd_amount:.2f}")
        return True


class StripeAdapter(PaymentGateway):
    def __init__(self, stripe: StripeAPI) -> None:
        self._stripe = stripe

    def charge(self, amount_uah: float, description: str) -> bool:
        usd = amount_uah * StripeAPI.UAH_TO_USD
        txn = self._stripe.make_payment(usd, description)
        return txn.startswith("txn_ok")

    def refund(self, amount_uah: float) -> bool:
        usd = amount_uah * StripeAPI.UAH_TO_USD
        return self._stripe.reverse_payment(usd)


class CashPayment(PaymentGateway):
    def charge(self, amount_uah: float, description: str) -> bool:
        print(f"[Cash] Отримано {amount_uah:.2f} грн | {description}")
        return True

    def refund(self, amount_uah: float) -> bool:
        print(f"[Cash] Повернуто {amount_uah:.2f} грн")
        return True


# =============================================================================
# Observer (Behavioral)
# =============================================================================

class RentalEventListener(ABC):
    @abstractmethod
    def on_rental_event(self, event: str, order: RentalOrder) -> None:
        pass


class EmailNotifier(RentalEventListener):
    def on_rental_event(self, event: str, order: RentalOrder) -> None:
        messages = {
            "created": "Ваше замовлення підтверджено",
            "completed": "Дякуємо за оренду!",
            "cancelled": "Ваше замовлення скасовано",
        }
        msg = messages.get(event, event)
        print(f"[Email] customer#{order.customer_id}: {msg}")


class PushNotifier(RentalEventListener):
    def on_rental_event(self, event: str, order: RentalOrder) -> None:
        print(f"[Push] Оренда {event} | авто #{order.car_id}")


class SMSNotifier(RentalEventListener):
    def on_rental_event(self, event: str, order: RentalOrder) -> None:
        print(f"[SMS] customer#{order.customer_id}: Оренда {event}")


class RentalEventManager:
    def __init__(self) -> None:
        self._listeners: list[RentalEventListener] = []

    def subscribe(self, listener: RentalEventListener) -> None:
        self._listeners.append(listener)

    def notify(self, event: str, order: RentalOrder) -> None:
        for listener in self._listeners:
            listener.on_rental_event(event, order)


# =============================================================================
# Service
# =============================================================================

class CarRentalService:
    def __init__(self, gateway: PaymentGateway, events: RentalEventManager):
        self._gateway = gateway
        self._events = events
        self._orders: list[RentalOrder] = []

    def place_order(self, order: RentalOrder) -> str:
        success = self._gateway.charge(
            order.total_price,
            f"Оренда авто #{order.car_id} на {order.days} д."
        )

        if not success:
            return "Платіж відхилено"

        self._orders.append(order)
        self._events.notify("created", order)
        return f"Замовлення оформлено. Сума: {order.total_price:.0f} грн"

    def complete_order(self, order: RentalOrder) -> None:
        self._events.notify("completed", order)

    def cancel_order(self, order: RentalOrder) -> str:
        refunded = self._gateway.refund(order.total_price)
        if refunded:
            self._events.notify("cancelled", order)
            return "Оренду скасовано"
        return "Помилка повернення"


# =============================================================================
# Demo
# =============================================================================

if __name__ == "__main__":
    gateway = StripeAdapter(StripeAPI())

    events = RentalEventManager()
    events.subscribe(EmailNotifier())
    events.subscribe(PushNotifier())
    events.subscribe(SMSNotifier())

    service = CarRentalService(gateway, events)

    order = (
        RentalBuilder()
        .set_car(3, 1200)
        .set_customer(7)
        .set_dates(date(2026, 5, 1), date(2026, 5, 5))
        .add_insurance()
        .add_gps()
        .set_promo("WELCOME10")
        .build()
    )

    print(service.place_order(order))
    service.complete_order(order)