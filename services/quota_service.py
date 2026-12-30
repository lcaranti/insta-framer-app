import os
import calendar
from datetime import datetime, timezone

from fastapi import HTTPException, status
from firebase_admin import firestore


class QuotaService:
    @property
    def db_name(self) -> str | None:
        return os.environ.get("DATABASE_USAGE_LIMITS")

    @property
    def max_images(self) -> int:
        return int(os.environ.get("MAX_IMAGES", "10"))

    @property
    def max_chat_invocations(self) -> int:
        return int(os.environ.get("MAX_CHAT_INVOCATIONS", "30"))

    @property
    def max_global_images(self) -> int:
        return int(os.environ.get("MAX_GLOBAL_DAILY_IMAGES", "200"))

    @property
    def max_global_chats(self) -> int:
        return int(os.environ.get("MAX_GLOBAL_DAILY_CHATS", "300"))

    def _get_client(self) -> firestore.Client:
        if self.db_name:
            client = firestore.client(database_id=self.db_name)
        else:
            client = firestore.client()
        return client

    def _get_doc_ref(
        self, client: firestore.Client, uid: str, date_str: str | None = None
    ) -> firestore.DocumentReference:
        day = date_str or datetime.now(timezone.utc).strftime("%Y-%m-%d")
        return client.collection("usage-limits").document(uid).collection("daily").document(day)

    def _get_global_doc_ref(self, client: firestore.Client) -> firestore.DocumentReference:
        return self._get_doc_ref(client, "_global")

    def _validate_limits(
        self,
        global_data: dict[str, int],
        user_data: dict[str, int],
        image_count: int,
        chat_count: int,
    ) -> None:
        if image_count > 0 and global_data.get("image_count", 0) + image_count > self.max_global_images:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Global daily image upload limit reached. Please try again tomorrow.",
            )
        elif chat_count > 0 and global_data.get("chat_count", 0) + chat_count > self.max_global_chats:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Global daily AI limit reached. Please try again tomorrow.",
            )
        elif image_count > 0 and user_data.get("image_count", 0) + image_count > self.max_images:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Daily image upload quota exceeded.",
            )
        elif chat_count > 0 and user_data.get("chat_count", 0) + chat_count > self.max_chat_invocations:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Daily chat quota exceeded.",
            )

    def reserve_quota(self, uid: str, image_count: int = 0, chat_count: int = 0) -> None:
        """Atomically checks and increments per-user and global daily quotas."""
        if image_count > 0 or chat_count > 0:
            client = self._get_client()
            user_ref = self._get_doc_ref(client, uid)
            global_ref = self._get_global_doc_ref(client)

            # Firestore transactions use optimistic concurrency control so concurrent
            # requests cannot slip past daily or global spend caps (TOCTOU prevention).
            @firestore.transactional
            def _reserve_in_transaction(transaction: firestore.Transaction) -> None:
                global_snapshot = global_ref.get(transaction=transaction)
                user_snapshot = user_ref.get(transaction=transaction)

                global_data = (global_snapshot.to_dict() or {}) if global_snapshot.exists else {}
                user_data = (user_snapshot.to_dict() or {}) if user_snapshot.exists else {}

                self._validate_limits(global_data, user_data, image_count, chat_count)

                user_updates: dict[str, int] = {}
                global_updates: dict[str, int] = {}
                if image_count > 0:
                    user_updates["image_count"] = user_data.get("image_count", 0) + image_count
                    global_updates["image_count"] = global_data.get("image_count", 0) + image_count
                if chat_count > 0:
                    user_updates["chat_count"] = user_data.get("chat_count", 0) + chat_count
                    global_updates["chat_count"] = global_data.get("chat_count", 0) + chat_count

                transaction.set(user_ref, user_updates, merge=True)
                transaction.set(global_ref, global_updates, merge=True)

            _reserve_in_transaction(client.transaction())

    def record_usage(self, uid: str, input_tokens: int, output_tokens: int, cost_usd_micros: int) -> None:
        """Adds token usage and estimated cost to the user's and the global daily totals."""
        if input_tokens > 0 or output_tokens > 0:
            client = self._get_client()
            # Increment is commutative, so concurrent requests can't lose each other's updates
            # without the read-then-write transaction that reserve_quota needs.
            updates = {
                "input_tokens": firestore.Increment(input_tokens),
                "output_tokens": firestore.Increment(output_tokens),
                "cost_usd_micros": firestore.Increment(cost_usd_micros),
            }
            batch = client.batch()
            batch.set(self._get_doc_ref(client, uid), updates, merge=True)
            batch.set(self._get_global_doc_ref(client), updates, merge=True)
            batch.commit()

    def get_usage(self, uid: str) -> dict[str, dict[str, int]]:
        """Returns today's quota usage and month-to-date token and cost totals for one user."""
        client = self._get_client()
        now = datetime.now(timezone.utc)
        days_in_month = calendar.monthrange(now.year, now.month)[1]
        month_refs = [
            self._get_doc_ref(client, uid, f"{now:%Y-%m}-{day:02d}") for day in range(1, days_in_month + 1)
        ]
        today_id = f"{now:%Y-%m-%d}"

        today_data: dict[str, int] = {}
        month_totals = {"input_tokens": 0, "output_tokens": 0, "cost_usd_micros": 0}
        for snapshot in client.get_all(month_refs):
            if snapshot.exists:
                data = snapshot.to_dict() or {}
                for key in month_totals:
                    month_totals[key] += int(data.get(key, 0))
                if snapshot.id == today_id:
                    today_data = data

        return {
            "today": {
                "images_used": int(today_data.get("image_count", 0)),
                "images_limit": self.max_images,
                "chats_used": int(today_data.get("chat_count", 0)),
                "chats_limit": self.max_chat_invocations,
            },
            "month": month_totals,
        }


quota_service = QuotaService()
