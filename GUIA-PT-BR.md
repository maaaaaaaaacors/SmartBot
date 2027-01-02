<div align="center">

<br />

<img src="assets/smartbot-icon.png" alt="Ícone SmartBot" width="84" />

<h1>SmartBot — Guia em Português</h1>

<h3>Confie na sua IA. Verifique cada entrega.</h3>

<p>
  Pare de aceitar <em>"Tudo pronto!"</em> sem conferir requisitos, versão, vetos e fontes primárias.<br />
  CLI 100% offline em Python 3.9+ (zero dependências) + 4 skills <code>SKILL.md</code> para Claude Code, Codex e Cursor.
</p>

<p>
  <a href="README.md">
    <img src="https://img.shields.io/badge/English-README-1f2937?style=for-the-badge" alt="English README" />
  </a>
</p>

<br />

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/hero-dark.png">
  <source media="(prefers-color-scheme: light)" srcset="assets/hero-light.png">
  <img src="assets/hero-light.png" alt="SmartBot nos temas Claro e Escuro" width="100%" />
</picture>

</div>

<br />

---

<div align="center">

<h2>O problema em 1 demonstração clara</h2>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/smartbot-live-dark.gif">
  <source media="(prefers-color-scheme: light)" srcset="assets/smartbot-live-light.gif">
  <img src="assets/smartbot-live-light.gif" alt="SmartBot bloqueando entrega com versão errada, sem evidência e veto violado, protegendo .git via SHA-256 e listando fontes primárias para conferência" width="880" />
</picture>

</div>

<br />

---

<div align="center">

<h2>4 travas práticas, 100% locais</h2>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/modes-dark.png">
  <source media="(prefers-color-scheme: light)" srcset="assets/modes-light.png">
  <img src="assets/modes-light.png" alt="Módulos do SmartBot: verify, snapshot SHA-256, lessons e impact" width="100%" />
</picture>

</div>

<br />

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

## Limites honestos

> [!NOTE]
> - `smartbot verify` confere os campos declarados no contrato (versão, partes obrigatórias, evidências e vetos). Quando devolve `EXIT 0 (verify_sources)`, **quem chamou ainda precisa abrir os arquivos/logs declarados** para confirmar que são reais.
> - As 4 skills são instruções locais (`SKILL.md`) para Claude Code / Codex — não interceptam automaticamente toda mensagem fora do fluxo.
> - `smartbot snapshot` salva apenas arquivos incluídos no snapshot (pula `.git` e arquivos sensíveis como `.env`) e restaura sem apagar `.git` (raiz ou aninhado), links ou arquivos criados fora do manifesto. Só restaure cópias criadas por você mesmo.

**Exemplos inclusos:** [`examples/delivery_broken.json`](examples/delivery_broken.json) · [`examples/delivery_fixed.json`](examples/delivery_fixed.json)

## Licença

MIT — código aberto, 100% offline e sem telemetria.
