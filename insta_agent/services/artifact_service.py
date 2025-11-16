from typing import Dict
import uuid

class ArtifactService:
    """A service to manage artifacts in memory."""

    def __init__(self):
        self._artifacts: Dict[str, bytes] = {}

    def save_artifact(self, artifact_data: bytes) -> str:
        """Saves an artifact to the in-memory store.

        Args:
            artifact_data: The artifact data in bytes.

        Returns:
            The ID of the saved artifact.
        """
        artifact_id = str(uuid.uuid4())
        self._artifacts[artifact_id] = artifact_data
        print(f"Saved artifact with ID: {artifact_id}")
        return artifact_id

    def get_artifact(self, artifact_id: str) -> bytes | None:
        """Retrieves an artifact from the in-memory store.

        Args:
            artifact_id: The ID of the artifact to retrieve.

        Returns:
            The artifact data in bytes, or None if not found.
        """
        return self._artifacts.get(artifact_id)

# In-memory singleton instance
artifact_service = ArtifactService()
