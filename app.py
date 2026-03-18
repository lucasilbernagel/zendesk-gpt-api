import os
import re
import html
import requests
from fastapi import FastAPI, HTTPException
from dotenv import load_dotenv

load_dotenv()

app = FastAPI()

subdomain = os.getenv("ZENDESK_SUBDOMAIN")
email = os.getenv("ZENDESK_EMAIL")
token = os.getenv("ZENDESK_API_TOKEN")

def zendesk_get(url: str):
    response = requests.get(
        url,
        auth=(f"{email}/token", token),
        headers={"Accept": "application/json"},
        timeout=30
    )

    if response.status_code >= 400:
        raise HTTPException(status_code=response.status_code, detail=response.text)

    return response.json()

def clean_text(text: str) -> str:
    if not text:
        return ""

    text = html.unescape(text)
    text = text.replace("\xa0", " ")
    text = text.replace("&nbsp;", " ")

    # Remove imagens markdown
    text = re.sub(r'!\[.*?\]\(.*?\)', '[imagem removida]', text)

    # Corta histórico comum de e-mail
    cut_patterns = [
        r'-----Original Message-----',
        r'^From:',
        r'^De:',
        r'^Enviado el:',
        r'^Sent:',
        r'^Subject:',
        r'^Asunto:',
        r'^Información Interna',
        r'^⚠️ Precaución',
    ]

    lines = text.splitlines()
    cleaned_lines = []

    for line in lines:
        stop = False
        for pattern in cut_patterns:
            if re.match(pattern, line.strip(), flags=re.IGNORECASE):
                stop = True
                break
        if stop:
            break
        cleaned_lines.append(line)

    text = "\n".join(cleaned_lines)

    # Remove excesso de linhas em branco
    text = re.sub(r'\n\s*\n+', '\n\n', text)

    # Remove excesso de espaços
    text = re.sub(r'[ \t]+', ' ', text)

    return text.strip()
@app.get("/test-zendesk")
def test_zendesk():
    url = f"https://{subdomain}.zendesk.com/api/v2/tickets.json?page[size]=1"
    return zendesk_get(url)

@app.get("/ticket/{ticket_id}")
def get_ticket(ticket_id: int):
    url = f"https://{subdomain}.zendesk.com/api/v2/tickets/{ticket_id}.json"
    data = zendesk_get(url)

    ticket = data.get("ticket", {})

    return {
        "id": ticket.get("id"),
        "subject": clean_text(ticket.get("subject")),
        "status": ticket.get("status"),
        "priority": ticket.get("priority"),
        "type": ticket.get("type"),
        "created_at": ticket.get("created_at"),
        "updated_at": ticket.get("updated_at"),
        "description": clean_text(ticket.get("description")),
        "tags": ticket.get("tags", [])
    }

@app.get("/ticket/{ticket_id}/comments")
def get_ticket_comments(ticket_id: int):
    url = f"https://{subdomain}.zendesk.com/api/v2/tickets/{ticket_id}/comments.json"
    data = zendesk_get(url)

    comments = data.get("comments", [])

    return {
        "ticket_id": ticket_id,
        "total_comments": len(comments),
        "comments": [
            {
                "id": c.get("id"),
                "public": c.get("public"),
                "author_id": c.get("author_id"),
                "created_at": c.get("created_at"),
                "body": clean_text(c.get("body"))
            }
            for c in comments
        ]
    }

@app.get("/ticket/{ticket_id}/full")
def get_ticket_full(ticket_id: int):
    ticket_url = f"https://{subdomain}.zendesk.com/api/v2/tickets/{ticket_id}.json"
    comments_url = f"https://{subdomain}.zendesk.com/api/v2/tickets/{ticket_id}/comments.json"

    ticket_data = zendesk_get(ticket_url)
    comments_data = zendesk_get(comments_url)

    ticket = ticket_data.get("ticket", {})
    comments = comments_data.get("comments", [])

    public_comments = []
    internal_comments = []

    for c in comments:
        item = {
            "id": c.get("id"),
            "author_id": c.get("author_id"),
            "created_at": c.get("created_at"),
            "body": clean_text(c.get("body"))
        }

        if c.get("public") is True:
            public_comments.append(item)
        else:
            internal_comments.append(item)

    return {
        "ticket": {
            "id": ticket.get("id"),
            "subject": clean_text(ticket.get("subject")),
            "status": ticket.get("status"),
            "priority": ticket.get("priority"),
            "type": ticket.get("type"),
            "created_at": ticket.get("created_at"),
            "updated_at": ticket.get("updated_at"),
            "description": clean_text(ticket.get("description")),
            "tags": ticket.get("tags", [])
        },
        "comments_summary": {
            "total_comments": len(comments),
            "public_comments": len(public_comments),
            "internal_comments": len(internal_comments)
        },
        "public_comments": public_comments,
        "internal_comments": internal_comments
    }