#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""O início rápido tem de funcionar numa máquina limpa.

O compose declara uma rede e um volume como `external: true` — de propósito, porque são
compartilhados com o n8n e um `docker compose down` aqui não pode apagá-los. O preço é que
`docker compose up` aborta com "declared as external, but could not be found" enquanto eles não
existirem, e nem o README nem o lançador diziam como criá-los. Este teste cobra os dois.
Não sobe container: só lê os arquivos.
"""
from pathlib import Path

import yaml

RAIZ = Path(__file__).resolve().parents[1]
COMPOSE = RAIZ / "docker-compose.yml"
LANCADOR = RAIZ / "abrir_omica.bat"
README = RAIZ / "README.md"


def _externos() -> set[str]:
    doc = yaml.safe_load(COMPOSE.read_text(encoding="utf-8"))
    nomes = set()
    for secao in ("networks", "volumes"):
        for nome, corpo in (doc.get(secao) or {}).items():
            if isinstance(corpo, dict) and corpo.get("external"):
                nomes.add(corpo.get("name") or nome)
    return nomes


def test_recurso_externo_esta_no_lancador_e_no_leiame():
    externos = _externos()
    assert externos, "o compose deixou de ter recurso external — revise este teste"
    bat = LANCADOR.read_text(encoding="cp1252")
    leiame = README.read_text(encoding="utf-8")
    for nome in externos:
        assert nome in bat, f"{nome} é external e o abrir_omica.bat não o cria"
        assert nome in leiame, f"{nome} é external e o README não diz como criá-lo"


def test_lancador_usa_a_propria_pasta():
    # apontava para C:\github\omica, pasta que não existe: copiado para o Startup, falhava
    bat = LANCADOR.read_text(encoding="cp1252")
    assert "%~dp0" in bat
    assert "c:\\github\\" not in bat.lower(), "caminho absoluto da máquina do autor no lançador"


def test_lancador_para_quando_o_up_falha():
    bat = LANCADOR.read_text(encoding="cp1252")
    i = bat.find("docker compose up -d")
    assert i > 0
    assert "if errorlevel 1" in bat[i:], "o lançador anunciava sucesso mesmo com o up falhando"
