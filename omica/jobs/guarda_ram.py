"""guarda_ram.py — orçamento de RAM antes de enfileirar qualquer job.

Regra operacional da máquina de 32 GB: nunca lançar job se o uso total do sistema
passar de 80% (ram_max_pct), e a soma de mem_gb declarada dos jobs ativos mais o
job novo não pode estourar OMICA_MAX_RAM_GB. O que exceder é recusado com
mensagem clara — nunca estourar para swap.
"""
from __future__ import annotations

import json
import os
import time

import psutil

from omica.config import get_config


class RecusadoPorRAM(RuntimeError):
    """Job recusado pela guarda de RAM. A mensagem já vem pronta para a UI."""


def uso_ram_pct() -> float:
    return float(psutil.virtual_memory().percent)


#: Depois de quantas horas sem atualizacao um job `queued` deixa de segurar orcamento.
#: Um job que morreu na fila (servidor derrubado, worker que nunca pegou) fica `queued`
#: para sempre no status.json e, sem este corte, reservava RAM que ninguem usa ate alguem
#: apagar a pasta na mao -- a plataforma recusava job novo por causa de um resto.
#: `running` NAO expira: job vivo pode passar horas sem escrever status, e o preco de
#: liberar o orcamento de quem esta de fato na memoria seria estourar para swap.
IDADE_MAX_QUEUED_H = float(os.environ.get("OMICA_IDADE_MAX_QUEUED_H", "6"))


def _horas_desde(updated: object) -> float | None:
    """Horas desde o `updated` do status.json (hora local, como o queue.write_status grava)."""
    if not isinstance(updated, str):
        return None
    try:
        quando = time.mktime(time.strptime(updated, "%Y-%m-%dT%H:%M:%S"))
    except ValueError:
        return None
    return max(0.0, (time.time() - quando) / 3600.0)


def jobs_ativos_mem_gb() -> float:
    """Soma de mem_gb declarada dos jobs ativos (status.json).

    Conta `running` sempre e `queued` so enquanto for recente: ver IDADE_MAX_QUEUED_H.
    """
    cfg = get_config()
    total = 0.0
    if not cfg.jobs_dir.exists():
        return total
    for status_file in cfg.jobs_dir.glob("*/status.json"):
        try:
            dados = json.loads(status_file.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            continue
        estado = dados.get("status")
        if estado == "queued":
            idade = _horas_desde(dados.get("updated"))
            if idade is not None and idade > IDADE_MAX_QUEUED_H:
                continue        # resto de fila: nao segura orcamento
        elif estado != "running":
            continue
        total += float(dados.get("mem_gb", 0.0))
    return total


def autorizar(mem_gb_novo: float) -> None:
    """Levanta RecusadoPorRAM se o job novo não couber no orçamento."""
    cfg = get_config()
    pct = uso_ram_pct()
    if pct >= cfg.ram_max_pct:
        raise RecusadoPorRAM(
            f"RAM do sistema em {pct:.0f}% (limite {cfg.ram_max_pct}%). "
            "Aguarde os jobs atuais terminarem antes de lançar outro."
        )
    ativos = jobs_ativos_mem_gb()
    if ativos + mem_gb_novo > cfg.max_ram_gb:
        raise RecusadoPorRAM(
            f"Orçamento de RAM dos jobs estourado: {ativos:.1f} GB ativos + "
            f"{mem_gb_novo:.1f} GB pedidos > {cfg.max_ram_gb:.0f} GB (OMICA_MAX_RAM_GB)."
        )
