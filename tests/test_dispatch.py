"""Dispatch: runtime → fila certa, templates de cmd, e recusas explícitas
(fila especializada sem Redis; runtimes de fases futuras)."""
import pytest

from omica.jobs import dispatch
from omica.jobs.queue import FilaIndisponivel


def test_fila_por_runtime():
    assert dispatch.fila_para_runtime("image:omica-bioinfo") == "bioinfo"
    assert dispatch.fila_para_runtime("image:omica-worker") == "omica"


def test_runtime_de_fase_futura_recusa_com_mensagem_clara():
    with pytest.raises(dispatch.RuntimeIndisponivel, match="fase 5"):
        dispatch.fila_para_runtime("conda:datascience")
    with pytest.raises(dispatch.RuntimeIndisponivel, match="fase 4"):
        dispatch.fila_para_runtime("profile:nfcore")
    with pytest.raises(dispatch.RuntimeIndisponivel, match="sem fila"):
        dispatch.fila_para_runtime("image:imagem-fantasma")


def test_montar_cmd_substitui_dados(cfg):
    _, spec = dispatch._resolver("genomica", "extracao_demo")
    cmd = dispatch.montar_cmd(spec)
    assert str(cfg.data_dir) in cmd
    assert "{dados}" not in cmd


def test_script_bioinfo_sem_redis_recusa(cfg):
    # Ambiente de teste não tem Redis: fila "bioinfo" deve recusar com
    # instrução acionável, nunca rodar bcftools no container errado.
    with pytest.raises(FilaIndisponivel, match="docker compose up"):
        dispatch.lancar_script("genomica", "extracao_demo")


def test_script_desconhecido():
    with pytest.raises(KeyError):
        dispatch.lancar_script("genomica", "nao_existe")


def test_dividir_cmd_preserva_barra_invertida_do_host(monkeypatch):
    """T-0020: no host Windows o argv perdia a barra invertida de `{dados}`.

    `shlex.split` POSIX transforma `E:\\data\\x` em `E:datax`, e o worker do fallback de
    thread procurava um caminho que nao existe. Dentro do container (`/data`) o argv tem de
    sair IGUAL ao de antes, senao o plano selado e o golden mudariam de sha.
    """
    import os

    from omica.jobs.queue import dividir_cmd

    monkeypatch.setattr(os, "name", "nt")
    assert dividir_cmd(r"python s.py --dados E:\data\1000bg\x.vcf") == [
        "python", "s.py", "--dados", r"E:\data\1000bg\x.vcf"]
    assert dividir_cmd('python s.py --dir "C:\\meus dados\\a b"') == [
        "python", "s.py", "--dir", r"C:\meus dados\a b"]

    monkeypatch.setattr(os, "name", "posix")
    assert dividir_cmd("python s.py --dados /data/1000bg/x.vcf") == [
        "python", "s.py", "--dados", "/data/1000bg/x.vcf"]
