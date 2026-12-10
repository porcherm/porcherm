# Como usar

1. Este já é o teu repositório de perfil (porcherm/porcherm).
2. Extrai o zip por cima da tua pasta local do repo (substitui o README.md) e faz o push.
3. Em `config.json` e `README.md`, troca `SEU-USUARIO` pelo teu usuário do LinkedIn.
4. Em **Settings → Actions → General → Workflow permissions**, marca **Read and write**.
5. Em **Actions → Atualizar cards do README → Run workflow**, roda uma vez. Depois ele atualiza sozinho todo dia.

## Testar no PC
```
python scripts/render_readme_cards.py --demo            # dados de exemplo
set GITHUB_TOKEN=seu_token && python scripts/render_readme_cards.py   # dados reais (Windows/cmd)
```
Abre os arquivos de `cards/` no navegador pra ver a animação.

## Opcional
- **Contribuições de repos privados:** cria um token (fine-grained, leitura) e salva como secret `GH_STATS_TOKEN`.
- **Fonte própria:** coloca `display.woff2` e `body.woff2` na pasta `fonts/` (ex.: Geist). O script embute sozinho.
- **Cores/textos:** paleta no topo do script; nome, cargo e stack em `config.json`.
