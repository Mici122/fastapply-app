"""
COURS 2 (Storage on the Cloud) & COURS 5 (12-Factor IV: Backing Services)
=========================================================================
Gestionnaire unifié des services Azure Storage Account :
1. Azure Blobs  (Object Storage) : Stockage des PDF générés (CV & Lettres)
2. Azure Queues (Queue Storage)  : Envoi d'événements asynchrones (< 64 KB) au worker Serverless
3. Azure Tables (Table Storage)  : Journal d'audit NoSQL Clé-Valeur (PartitionKey + RowKey)

Conformément à la méthodologie Twelve-Factor App (Facteur IV & X Dev/Prod Parity) :
- Si `AZURE_STORAGE_CONNECTION_STRING` est défini (Azure Cloud ou émulateur Azurite dans Docker),
  utilise les SDK officiels Azure (`azure-storage-blob`, `azure-storage-queue`, `azure-data-tables`).
- Sinon (lancement local sans Docker), bascule automatiquement sur un stockage local émulé
  dans `local_cloud_storage/` pour que l'application fonctionne sur n'importe quelle machine sans configuration.
"""

import json
import os
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

LOCAL_STORAGE_DIR = Path(__file__).parent / "local_cloud_storage"
BLOB_CONTAINER_NAME = "candidatures-pdfs"
QUEUE_NAME = "pdf-generation-events"
TABLE_NAME = "candidaturesaudit"


class CloudStorageManager:
    def __init__(self) -> None:
        self.conn_str = os.getenv("AZURE_STORAGE_CONNECTION_STRING", "").strip()
        self.mode = "local_emulated"
        self._blob_client = None
        self._queue_client = None
        self._table_client = None

        if self.conn_str:
            try:
                from azure.storage.blob import BlobServiceClient
                from azure.storage.queue import QueueClient
                from azure.data.tables import TableServiceClient

                self._blob_service = BlobServiceClient.from_connection_string(self.conn_str)
                self._blob_container = self._blob_service.get_container_client(BLOB_CONTAINER_NAME)
                if not self._blob_container.exists():
                    self._blob_container.create_container()

                self._queue_client = QueueClient.from_connection_string(self.conn_str, QUEUE_NAME)
                try:
                    self._queue_client.create_queue()
                except Exception:
                    pass

                self._table_service = TableServiceClient.from_connection_string(self.conn_str)
                self._table_client = self._table_service.create_table_if_not_exists(TABLE_NAME)
                self.mode = "azure_storage_account"
            except Exception as e:
                print(f"[CloudStorage] Fallback local activé (Azure SDK/Azurite non joignable : {e})")
                self._init_local()
        else:
            self._init_local()

    def _init_local(self) -> None:
        self.mode = "local_emulated"
        (LOCAL_STORAGE_DIR / "blobs" / BLOB_CONTAINER_NAME).mkdir(parents=True, exist_ok=True)
        (LOCAL_STORAGE_DIR / "queues").mkdir(parents=True, exist_ok=True)
        (LOCAL_STORAGE_DIR / "tables").mkdir(parents=True, exist_ok=True)

    # ------------------------------------------------------------------
    # 1. AZURE BLOBS (Object Storage - Cours 2 Slide 27-32)
    # ------------------------------------------------------------------
    def upload_pdf_blob(self, app_id: int, doc_type: str, pdf_bytes: bytes, metadata: Dict[str, str]) -> str:
        blob_name = f"candidature_{app_id}/{doc_type}_{app_id}.pdf"
        if self.mode == "azure_storage_account":
            blob_client = self._blob_container.get_blob_client(blob_name)
            blob_client.upload_blob(pdf_bytes, overwrite=True, metadata=metadata)
            return f"azure-blob://{BLOB_CONTAINER_NAME}/{blob_name}"

        # Fallback local imitant la structure du conteneur Blob
        target = LOCAL_STORAGE_DIR / "blobs" / BLOB_CONTAINER_NAME / f"candidature_{app_id}"
        target.mkdir(parents=True, exist_ok=True)
        file_path = target / f"{doc_type}_{app_id}.pdf"
        file_path.write_bytes(pdf_bytes)
        meta_path = target / f"{doc_type}_{app_id}.meta.json"
        meta_path.write_text(
            json.dumps(
                {
                    "blob_name": blob_name,
                    "container": BLOB_CONTAINER_NAME,
                    "access_tier": "Hot",
                    "lifecycle_policy": "Hot -> Cool (30d) -> Cold (90d) -> Archive (180d) -> Delete (365d)",
                    "size_bytes": len(pdf_bytes),
                    "metadata": metadata,
                    "uploaded_at": datetime.now(timezone.utc).isoformat(),
                },
                indent=2,
            ),
            encoding="utf-8",
        )
        return f"local-blob://{BLOB_CONTAINER_NAME}/{blob_name}"

    # ------------------------------------------------------------------
    # 2. AZURE QUEUES (Asynchronous Messaging < 64 KB - Cours 2 Slide 38-44)
    # ------------------------------------------------------------------
    def enqueue_pdf_event(self, event_payload: Dict[str, Any]) -> str:
        message_id = str(uuid.uuid4())
        envelope = {
            "message_id": message_id,
            "queue": QUEUE_NAME,
            "event_type": "PDF_CANDIDATURE_GENERATED",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "payload": event_payload,
        }
        msg_str = json.dumps(envelope, ensure_ascii=False)

        if self.mode == "azure_storage_account" and self._queue_client:
            self._queue_client.send_message(msg_str)
            return message_id

        queue_file = LOCAL_STORAGE_DIR / "queues" / f"{QUEUE_NAME}.jsonl"
        with open(queue_file, "a", encoding="utf-8") as f:
            f.write(msg_str + "\n")
        return message_id

    # ------------------------------------------------------------------
    # 3. AZURE TABLES (NoSQL Key-Value Store - Cours 2 Slide 45-49)
    #    Utilise obligatoirement PartitionKey + RowKey comme vu au Cours 2 Slide 48
    # ------------------------------------------------------------------
    def insert_audit_entity(
        self,
        entreprise: str,
        poste: str,
        app_id: int,
        mode_ia: str,
        blob_cv_uri: str,
        blob_lm_uri: str,
    ) -> Dict[str, Any]:
        partition_key = (entreprise or "Entreprise").strip().replace(" ", "_")[:32] or "Default"
        row_key = f"app_{app_id}_{int(datetime.now(timezone.utc).timestamp())}"

        entity = {
            "PartitionKey": partition_key,
            "RowKey": row_key,
            "ApplicationId": app_id,
            "Entreprise": entreprise,
            "Poste": poste,
            "GenerationMode": mode_ia,
            "BlobCvUri": blob_cv_uri,
            "BlobLettreUri": blob_lm_uri,
            "AccessTier": "Hot",
            "CreatedAt": datetime.now(timezone.utc).isoformat(),
        }

        if self.mode == "azure_storage_account" and self._table_client:
            self._table_client.upsert_entity(entity=entity)
            return entity

        table_file = LOCAL_STORAGE_DIR / "tables" / f"{TABLE_NAME}.jsonl"
        with open(table_file, "a", encoding="utf-8") as f:
            f.write(json.dumps(entity, ensure_ascii=False) + "\n")
        return entity

    def list_audit_entities(self, limit: int = 25) -> List[Dict[str, Any]]:
        if self.mode == "azure_storage_account" and self._table_client:
            items = list(self._table_client.list_entities())
            items.sort(key=lambda x: x.get("CreatedAt", ""), reverse=True)
            return items[:limit]

        table_file = LOCAL_STORAGE_DIR / "tables" / f"{TABLE_NAME}.jsonl"
        if not table_file.exists():
            return []
        lines = [line.strip() for line in table_file.read_text(encoding="utf-8").splitlines() if line.strip()]
        entities = [json.loads(line) for line in lines]
        entities.reverse()
        return entities[:limit]

    def list_queue_messages(self, limit: int = 20) -> List[Dict[str, Any]]:
        if self.mode == "azure_storage_account" and self._queue_client:
            peeked = self._queue_client.peek_messages(max_messages=min(limit, 32))
            results = []
            for m in peeked:
                try:
                    results.append(json.loads(m.content))
                except Exception:
                    results.append({"raw": m.content})
            return results

        queue_file = LOCAL_STORAGE_DIR / "queues" / f"{QUEUE_NAME}.jsonl"
        if not queue_file.exists():
            return []
        lines = [line.strip() for line in queue_file.read_text(encoding="utf-8").splitlines() if line.strip()]
        msgs = [json.loads(line) for line in lines]
        msgs.reverse()
        return msgs[:limit]

    def get_status(self) -> Dict[str, Any]:
        return {
            "storage_mode": self.mode,
            "blob_container": BLOB_CONTAINER_NAME,
            "queue_name": QUEUE_NAME,
            "table_name": TABLE_NAME,
            "lifecycle_policy": "Hot -> Cool (30j) -> Cold (90j) -> Archive (180j) -> Delete (365j)",
            "replication": os.getenv("AZURE_STORAGE_REPLICATION", "ZRS (Zone-Redundant Storage)"),
        }

