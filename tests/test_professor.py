"""Professor Ômico: catálogo fiel ao registry, validação de plano contra o
catálogo (LLM nunca executa nada fora dele) e parsing robusto da resposta.
Nenhum teste chama o Ollama — o motor é opcional por contrato."""
import re

import pytest

from omica import professor


def test_catalogo_contem_workflow_selado():
    cat = professor.catalogo()
    gen = next(m for m in cat["modulos"] if m["modulo"] == "genomica")
    wf = next(w for w in gen["workflows"] if w["id"] == "wf_painel_demo")
    # a data muda a cada re-execução legítima (05/10/2026 recarimbou os selos); o que
    # importa é o selo existir com forma de data
    assert re.fullmatch(r"\d{4}-\d{2}-\d{2}", wf["testado_em"])
    assert {s["id"] for s in gen["scripts"]} >= {"extracao_demo", "fst_racas"}


def test_vitrine_so_mostra_testados():
    for item in professor.workflows_testados():
        assert item["wf"].testado_em


def test_plano_fora_do_catalogo_e_rejeitado():
    plano = professor.Plano(acao="rodar_workflow", modulo="genomica",
                            alvo="wf_que_nao_existe", explicacao="x")
    assert "fora do catálogo" in professor._validar_contra_catalogo(plano)
    plano2 = professor.Plano(acao="rodar_script", modulo="modulo_fantasma",
                             alvo="x", explicacao="x")
    assert "fora do catálogo" in professor._validar_contra_catalogo(plano2)


def test_plano_valido_passa():
    plano = professor.Plano(acao="rodar_workflow", modulo="genomica",
                            alvo="wf_painel_demo", explicacao="x")
    assert professor._validar_contra_catalogo(plano) is None
    assert professor._validar_contra_catalogo(
        professor.Plano(acao="explicar", explicacao="x")) is None


def test_extrair_json_ignora_think_e_texto_solto():
    bruto = '<think>vou pensar...</think>\nClaro! {"acao": "explicar", "explicacao": "oi"} fim'
    dados = professor._extrair_json(bruto)
    assert dados["acao"] == "explicar"
    with pytest.raises(ValueError):
        professor._extrair_json("<think>só pensamento</think>")


def test_com_arquivo_informado_nao_oferece_executar(monkeypatch):
    """O botão de executar não carrega parâmetro nenhum.

    O POST de `/professor` dispara o script com os valores padrão do módulo. Se o usuário
    informou um caminho de arquivo, executar dali rodaria com OUTRO arquivo, sem aviso. Com
    arquivo, a página passa a mandar o usuário ao formulário do módulo; sem arquivo, o botão
    continua, porque aí os padrões são mesmo o que ele pediu.
    """
    plano = {"status": "ok", "modelo": "fingido",
             "plano": {"acao": "rodar_script", "modulo": "genomica", "alvo": "qc_fastq",
                       "explicacao": "exemplo"},
             "biblioteca": []}
    monkeypatch.setattr(professor, "perguntar", lambda frase, arquivo="": plano)
    monkeypatch.setattr(professor, "motor_disponivel", lambda: (True, "fingido"))

    from fastapi.testclient import TestClient

    from omica.web.app import app
    client = TestClient(app)

    com = client.post("/professor/perguntar",
                      data={"frase": "controle de qualidade", "arquivo": r"E:\data\x.fastq.gz"})
    assert com.status_code == 200
    html_com = com.text
    assert "/modulos/genomica?lang=" in html_com, "faltou o link para o formulario do modulo"
    assert "/modulos/genomica/scripts/qc_fastq" not in html_com, "ainda oferece executar"

    sem = client.post("/professor/perguntar", data={"frase": "controle de qualidade", "arquivo": ""})
    assert "/modulos/genomica/scripts/qc_fastq" in sem.text
