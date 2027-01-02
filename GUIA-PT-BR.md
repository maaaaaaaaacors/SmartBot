# SmartBot — Guia Rápido em Português (Celular & Computador)

> **No celular?** Veja abaixo como o SmartBot pega entregas sem prova antes de você perder tempo revisando. Para testar no computador, salve o repositório com **⭐ Star** (opcional).

## O problema em 1 cena real

Quando você pede pra IA atualizar a `v2`, rodar testes e **não mexer em produção**, ela pode responder *"tudo pronto"* mesmo tendo editado a `v1`, esquecido a prova dos testes e tocado em produção:

<p align="center">
  <img src="assets/smartbot-vs-normal.gif" alt="SmartBot bloqueando entrega com versão errada, sem evidência e veto violado, e listando fontes primárias para conferência" width="100%" />
</p>

## Limites honestos (o que ele faz e o que não faz)
- `smartbot verify` confere os campos declarados no contrato (versão, partes obrigatórias, evidências e vetos). Quando devolve `EXIT 0 (verify_sources)`, **quem chamou ainda precisa abrir os arquivos/logs declarados** para confirmar que são reais.
- As 4 skills são instruções locais (`SKILL.md`) para Claude Code / Codex — não interceptam automaticamente toda mensagem fora do fluxo.
- `smartbot snapshot` salva apenas arquivos incluídos no snapshot (pula `.git` e arquivos sensíveis como `.env`) e restaura sem apagar `.git` (raiz ou aninhado), links ou arquivos criados fora do manifesto. Só restaure cópias criadas por você mesmo.

## Exemplos inclusos
- Entrega quebrada (barrada com 6 falhas): [`examples/delivery_broken.json`](examples/delivery_broken.json)
- Entrega corrigida (lista 2 fontes declaradas para conferência): [`examples/delivery_fixed.json`](examples/delivery_fixed.json)

## Como testar sem configurar nada no seu computador

**Pré-requisito:** Python 3.9+ (zero bibliotecas extras). Você pode rodar direto após baixar/clonar sem precisar de `pip`:

```bash
git clone https://github.com/marcusvinicius-io/SmartBot.git
cd SmartBot

# 1. Rodar a demonstração pronta em português (quebrado vs. corrigido)
python3 -B -m smartbot.cli demo --lang pt

# 2. (Opcional) Instalar o comando global `smartbot` e as 4 skills
pip install -e .
smartbot install-skills --target all

# 3. Salvar backup de arquivos específicos antes de uma edição arriscada
python3 -B -m smartbot.cli snapshot create examples/delivery_fixed.json --label antes-edicao
```
