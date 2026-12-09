import hashlib
import hmac
import pytest

from src import limpeza


@pytest.mark.parametrize("nome_funcao,args,esperado", limpeza.CASOS)
def test_casos_embutidos_limpeza(nome_funcao, args, esperado):
    funcao = getattr(limpeza, nome_funcao)
    assert funcao(*args) == esperado


def test_pseudonimizacao_pf_hmac_sha256():
    cpf = limpeza.limpar_documento("111.444.777-35", "PF")
    assert cpf == "11144477735"

    chave_a = "chave-secreta-teste-1"
    chave_b = "chave-secreta-teste-2"

    hash_1 = hmac.new(chave_a.encode("utf-8"), cpf.encode("utf-8"), hashlib.sha256).hexdigest()
    hash_2 = hmac.new(chave_a.encode("utf-8"), cpf.encode("utf-8"), hashlib.sha256).hexdigest()
    hash_diferente = hmac.new(chave_b.encode("utf-8"), cpf.encode("utf-8"), hashlib.sha256).hexdigest()

    assert hash_1 == hash_2
    assert hash_1 != hash_diferente
    assert cpf not in hash_1