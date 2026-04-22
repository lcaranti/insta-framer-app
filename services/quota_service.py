import os
from datetime import datetime, timezone
from fastapi import HTTPException, status
from firebase_admin import firestore

class QuotaService:
    def __init__(self):
        self.db_name = os.environ.get("DATABASE_USAGE_LIMITS")
        self.max_images = int(os.environ.get("MAX_IMAGES", "10"))
        self.max_chat_invocations = int(os.environ.get("MAX_CHAT_INVOCATIONS", "30"))

    def _get_client(self) -> firestore.Client:
        if self.db_name:
            return firestore.client(database_id=self.db_name)
        return firestore.client()

    def _get_doc_ref(self, uid: str) -> firestore.DocumentReference:
        # Generate the YYYY-MM-DD string for the current UTC date
        date_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        return self._get_client().collection("usage-limits").document(uid).collection("daily").document(date_str)

    def check_quota(self, uid: str, check_images: bool = False, check_chats: bool = False) -> None:
        """ 
        Validates the user's daily quota for images or chat invocations.
        Raises an HTTPException (429) if the limit is exceeded.
        """
        doc_ref = self._get_doc_ref(uid)
        doc = doc_ref.get()
        
        if not doc.exists:
            return
            
        data = doc.to_dict() or {}
        
        if check_images:
            if data.get("image_count", 0) >= self.max_images:
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail="Daily image upload quota exceeded."
                )

        if check_chats:
            if data.get("chat_count", 0) >= self.max_chat_invocations:
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail="Daily chat quota exceeded."
                )

    def increment_quota(self, uid: str, image_count: int = 0, chat_count: int = 0) -> None:
        """
        Atomically increments the usage counts for a user's daily quota.
        """
        if image_count == 0 and chat_count == 0:
            return
            
        doc_ref = self._get_doc_ref(uid)
        updates = {}
        
        if image_count > 0:
            updates["image_count"] = firestore.Increment(image_count)
        if chat_count > 0:
            updates["chat_count"] = firestore.Increment(chat_count)
            
        doc_ref.set(updates, merge=True)

# Application-wide instance
quota_service = QuotaService()
