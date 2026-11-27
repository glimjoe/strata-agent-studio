"""Portable connectors for low-code consumers of the A2A task interface."""


def api_schema(base):
    request = {
        "type": "object",
        "properties": {
            "question": {"type": "string"},
            "backend": {"type": "string", "enum": ["local", "openai"]},
        },
        "required": ["question"],
    }
    return {
        "openapi": "3.0.3",
        "info": {
            "title": "Strata Evidence Research",
            "version": "2.0.0",
            "description": "Submit research to a Git-backed agent and inspect the completed artifact.",
        },
        "servers": [{"url": base}],
        "paths": {
            "/integrations/research": {
                "post": {
                    "operationId": "researchEvidence",
                    "summary": "检索证据并返回报告",
                    "requestBody": {
                        "required": True,
                        "content": {"application/json": {"schema": request}},
                    },
                    "responses": {
                        "200": {
                            "description": "研究报告",
                            "content": {
                                "application/json": {
                                    "schema": {
                                        "type": "object",
                                        "properties": {
                                            "id": {"type": "string"},
                                            "status": {"type": "string"},
                                            "answer": {"type": "string"},
                                            "citations": {
                                                "type": "array",
                                                "items": {"type": "string"},
                                            },
                                        },
                                    }
                                }
                            },
                        }
                    },
                }
            }
        },
    }


def n8n_workflow(base):
    trigger = {
        "id": "572ae155-039f-40d1-8940-ecf4573ea372",
        "name": "Manual Trigger",
        "type": "n8n-nodes-base.manualTrigger",
        "typeVersion": 1,
        "position": [0, 0],
        "parameters": {},
    }
    call = {
        "id": "a4e8b160-6061-47c1-8a2b-4adf934cc5b9",
        "name": "Strata Research",
        "type": "n8n-nodes-base.httpRequest",
        "typeVersion": 4.2,
        "position": [260, 0],
        "parameters": {
            "method": "POST",
            "url": base + "/integrations/research",
            "sendBody": True,
            "specifyBody": "json",
            "jsonBody": '{"question":"解释 ReAct 与证据的关系","backend":"local"}',
            "options": {},
        },
    }
    return {
        "name": "Strata · Evidence Research",
        "active": False,
        "nodes": [trigger, call],
        "connections": {
            "Manual Trigger": {
                "main": [[{"node": "Strata Research", "type": "main", "index": 0}]]
            }
        },
        "settings": {"executionOrder": "v1"},
    }
