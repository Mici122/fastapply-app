"""
COURS 3 (Compute on the Cloud - Serverless Computing, Slides 44-49)
===================================================================
Azure Function Event-Driven (`function_app.py`) :
- Déclenchée automatiquement lorsqu'un message JSON (< 64 KB) arrive dans la file
  Azure Queue Storage `pdf-generation-events` (Cours 2 Slide 38-44).
- Caractéristiques Serverless du Cours 3 (Slide 46) :
  * Event-driven execution (Queue trigger & HTTP trigger)
  * Automatic scaling (Scale-to-zero quand aucune candidature n'est générée)
  * Pay-per-execution billing model
"""

import json
import logging
import azure.functions as func

app = func.FunctionApp()


@app.queue_trigger(
    arg_name="msg",
    queue_name="pdf-generation-events",
    connection="AZURE_STORAGE_CONNECTION_STRING",
)
def process_pdf_generation_event(msg: func.QueueMessage) -> None:
    """
    Fonction Serverless déclenchée par chaque nouveau message dans Azure Queue Storage
    lorsqu'un candidat génère un pack CV + Lettre de motivation.
    """
    payload_raw = msg.get_body().decode("utf-8")
    logging.info("⚡ [Azure Function Queue Trigger] Message reçu : %s", payload_raw)

    try:
        envelope = json.loads(payload_raw)
        data = envelope.get("payload", {})
        logging.info(
            "✅ Candidature #%s archivée pour %s (%s) | Blob CV: %s",
            data.get("application_id"),
            data.get("entreprise"),
            data.get("poste"),
            data.get("blob_cv_uri"),
        )
    except Exception as exc:
        logging.error("Erreur de traitement de l'événement Queue : %s", exc)


@app.route(route="health", auth_level=func.AuthLevel.ANONYMOUS)
def serverless_health_check(req: func.HttpRequest) -> func.HttpResponse:
    """Endpoint HTTP Serverless de vérification de santé."""
    return func.HttpResponse(
        json.dumps({"status": "ok", "compute_model": "Azure Functions Serverless (Y1 Consumption Plan)"}),
        mimetype="application/json",
        status_code=200,
    )

