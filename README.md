# obsidian-vault-template

Template de um **vault Obsidian versionado no Git e feito para trabalhar com o Claude** (Claude Code e Claude Desktop). Ele resolve um problema simples: o Claude não lembra de uma sessão para a outra, e notas espalhadas em várias máquinas se desencontram.

A ideia: suas notas são arquivos Markdown num **repositório privado do GitHub**, que é a fonte única. O Obsidian edita, o plugin Git sincroniza sozinho, e o Claude lê e grava as notas usando regras definidas no `CLAUDE.md`.

> **Atenção: o vault que você criar a partir deste template deve ser um repositório PRIVADO.** Notas pessoais, nomes de máquina nas mensagens de commit e rascunhos não devem ficar públicos. Este repositório (o template) é público de propósito: ele não tem nenhuma nota sua.

## Sumário

1. [Como funciona](#como-funciona)
2. [O que vem no template](#o-que-vem-no-template)
3. [O que foi testado e o que não foi](#o-que-foi-testado-e-o-que-não-foi)
4. [Passo a passo](#passo-a-passo)
5. [Convenções das notas](#convenções-das-notas)
6. [Padronização de nomes (opcional)](#padronização-de-nomes-opcional)
7. [Conflitos entre máquinas](#conflitos-entre-máquinas)
8. [Limitações conhecidas](#limitações-conhecidas)
9. [Solução de problemas](#solução-de-problemas)
10. [Segurança](#segurança)
11. [Para quem mantém o template](#para-quem-mantém-o-template)
12. [Licença](#licença)

## Como funciona

```
 Máquina A (Obsidian + plugin Git)  ──┐
                                      ├──►  GitHub (repositório PRIVADO)  ◄── Action opcional:
 Máquina B (Obsidian + plugin Git)  ──┘          fonte única das notas            normaliza nomes de notas
        │
        └── Claude Code / Claude Desktop lê e grava as notas da pasta local,
            seguindo as regras do CLAUDE.md
```

- **Obsidian:** editor visual das notas (links, grafo, templates).
- **Plugin Git (obsidian-git):** a cada poucos minutos faz pull, commit e push.
- **`CLAUDE.md`:** convenções que o Claude Code lê sozinho quando roda dentro da pasta do vault.
- **`merge=union` (`.gitattributes`):** quando duas máquinas editam a mesma linha de uma nota, o Git mantém as duas versões em vez de gerar conflito.
- **MCP (opcional):** dá ao Claude acesso ao vault a partir de qualquer pasta, não só de dentro dele.

O vault **não** faz o Claude lembrar sozinho. O contexto só persiste se for escrito numa nota, e o Claude só o lê quando você pede ou quando uma regra manda ler. Veja o [passo 11](#passo-11--salvar-e-retomar-contexto).

## O que vem no template

| Caminho | Para que serve |
|---|---|
| `00-Inbox/` ... `05-Diario/`, `99-Anexos/` | Estrutura de pastas do vault (veja [Convenções](#convenções-das-notas)) |
| `99-Templates/` | Templates de nota: estudo, lab, projeto, decisão e diário |
| `CLAUDE.md` | Regras que o Claude segue neste vault |
| `.gitattributes` | `merge=union` para notas Markdown |
| `.obsidian/` | Configuração do Obsidian: pasta de templates, notas diárias, anexos |
| `.obsidian/plugins/obsidian-git/data.json` | Configurações pré-definidas do plugin Git (o plugin em si **não** vem junto) |
| `.github/workflows/normalize-names.yml` | Action que padroniza nomes de notas (opcional, começa só simulando) |
| `scripts/normalize_names.py` | Script da Action: padroniza nomes e reescreve `[[wikilinks]]` |
| `scripts/resolve-name-conflicts.sh` | Resolve conflito de nome com "o nome do remoto vence" |
| `tests/` | Testes dos dois scripts |

O plugin obsidian-git não vem incluído de propósito: ele é código de terceiros, e você deve instalá-lo pelo próprio Obsidian.

## O que foi testado e o que não foi

Versões verificadas em 2026-12-16.

**Testado de forma automatizada (Linux, com Git e Python):**
- 24 testes de `normalize_names.py`: geração do nome, reescrita de links (alias, `#seção`, embed, caminho, código), colisões, idade mínima, disjuntor e idempotência.
- 20 verificações de `resolve-name-conflicts.sh` em repositórios simulados: conflito `rename/rename` com edição preservada, só um lado renomeando, mesmo renome nos dois lados, árvore suja, nomes com acento e espaço.
- O comportamento do `merge=union` em merge e em rebase.
- O workflow rodando no GitHub **em modo simulação**, com sucesso.

**Validado manualmente pelo autor, no Windows:** clone do repositório, Obsidian com o plugin Git sincronizando nos dois sentidos (criação e exclusão de notas), MCP no Claude Code com escopo `user`, `CLAUDE.md` global e o fluxo de salvar e retomar contexto.

**Não validado:**
- O modo **aplicar** da Action (backup, renomeação e push) em uso real.
- `resolve-name-conflicts.sh` no Git Bash do Windows.
- Obsidian em Linux e macOS.
- O celular. O plugin Git do celular usa outra implementação de Git, que ignora o `.gitattributes`.
- Renomear só maiúsculas/minúsculas no Windows.
- Se as configurações do `data.json` são lidas quando o plugin é instalado depois do clone. Por isso o [passo 6](#passo-6--instalar-o-plugin-git) manda conferir as opções manualmente.

## Passo a passo

### Pré-requisitos

- Conta no GitHub.
- [Git](https://git-scm.com).
- [Obsidian](https://obsidian.md) (gratuito para uso pessoal).
- Opcionais: [Claude Code](https://code.claude.com/docs/en/overview) e Node.js (só para o MCP do passo 9).

### Passo 1 — Criar o seu vault a partir do template

1. Abra a página do template no GitHub e clique em **Use this template** > **Create a new repository**.
2. Escolha o nome (por exemplo `obsidian-vault`) e marque **Private**.
3. Crie o repositório.

Se o botão não aparecer, o template ainda não foi marcado como "Template repository" (veja [Para quem mantém o template](#para-quem-mantém-o-template)). Nesse caso, **não use fork**: um fork de repositório público é público e não pode ser tornado privado. Em vez disso, crie um repositório novo, vazio e privado no GitHub e envie o conteúdo para ele:

```bash
git clone https://github.com/Lopes-V/obsidian-vault-template meu-vault
cd meu-vault
git remote set-url origin https://github.com/<seu-usuario>/<seu-vault>
git push -u origin main
```

### Passo 2 — Instalar Git e Obsidian

Windows (PowerShell; depois feche e abra o terminal para o `git` entrar no PATH):

```powershell
winget install Git.Git
winget install Obsidian.Obsidian
```

Linux: `flatpak install flathub md.obsidian.Obsidian` e o Git do seu gerenciador de pacotes. macOS: `brew install git` e `brew install --cask obsidian`.

### Passo 3 — Autenticar o Git no GitHub

O repositório é privado, então o Git precisa estar logado. No Windows, o Git Credential Manager (vem com o Git) abre uma janela de login no navegador na primeira vez. Teste:

```bash
git ls-remote https://github.com/<seu-usuario>/<seu-vault>
```

Se mostrar uma lista de referências, está autenticado. Se pedir login ou falhar, resolva isso antes de seguir: o plugin depende do mesmo login para o push automático.

### Passo 4 — Clonar o vault

```bash
git clone https://github.com/<seu-usuario>/<seu-vault>
```

Escolha uma pasta que **não** seja sincronizada por OneDrive, Dropbox ou similares. Dois sistemas mexendo nos mesmos arquivos podem corromper a pasta `.git`. No Windows, algo como `C:\dev` é seguro.

### Passo 5 — Abrir como vault no Obsidian

1. Abra o Obsidian.
2. Escolha **Abrir pasta como cofre** (em inglês, *Open folder as vault*) e selecione a pasta clonada.
3. Confira se aparecem `00-Inbox`, `01-Projetos` ... `99-Templates` na barra lateral.

### Passo 6 — Instalar o plugin Git

1. **Configurações > Plugins da comunidade** (*Community plugins*). Desative o modo restrito (*Turn on community plugins*) e aceite o aviso de confiança.
2. **Procurar** (*Browse*), busque **Git** (autor Vinzent03), instale e ative. A versão usada nos testes foi a 2.44.0.
3. Abra as configurações do plugin e confira estas opções (os nomes na interface podem variar um pouco):
   - **Pull ao iniciar** (*Pull on startup*): ligado.
   - **Intervalo de commit automático**: 5 minutos.
   - **Intervalo de push automático**: 5 minutos.
   - **Intervalo de pull automático**: 5 minutos.
   - **Método de sincronização** (*Sync method*): **Merge**.
   - **Pull antes do push** (*Pull before push*): ligado.

Os mesmos valores estão em `.obsidian/plugins/obsidian-git/data.json`, caso queira comparar.

### Passo 7 — Testar a sincronização

1. Crie uma nota em `00-Inbox/`. Ao nomear, **não digite a extensão `.md`**: o Obsidian acrescenta sozinho (digitar `.md` gera `nome.md.md`).
2. Aperte `Ctrl+P` e rode **Git: Commit-and-sync**.
3. Confira no GitHub se apareceu um commit `vault backup: ...`.
4. Edite essa nota direto no site do GitHub, faça o commit, volte ao Obsidian e rode **Git: Pull**. A edição deve aparecer.

Se os dois sentidos funcionam, a sincronização está pronta. Em outra máquina, repita os passos 2 a 7.

### Passo 8 — Usar com o Claude Code

```bash
cd <pasta-do-vault>
claude
```

O Claude Code lê o `CLAUDE.md` da pasta automaticamente. Teste: "liste as pastas do vault" e "crie uma nota de estudo sobre X". A nota deve nascer com o frontmatter descrito em [Convenções](#convenções-das-notas).

### Passo 9 — (Opcional) Acesso ao vault de qualquer pasta, via MCP

Sem o MCP, o Claude só enxerga o vault quando você roda `claude` dentro da pasta. Com o MCP registrado no escopo `user`, qualquer sessão do Claude Code acessa o vault. Este template usa o servidor [`@bitbonsai/mcpvault`](https://www.npmjs.com/package/@bitbonsai/mcpvault).

Windows (o `npx` precisa do wrapper `cmd /c`). Troque o caminho pelo **caminho real do seu clone**:

```powershell
claude mcp add obsidian --scope user -- cmd /c npx -y @bitbonsai/mcpvault@0.19.1 C:\dev\obsidian-vault
```

Linux e macOS:

```bash
claude mcp add obsidian --scope user -- npx -y @bitbonsai/mcpvault@0.19.1 /caminho/do/obsidian-vault
```

- **Versão fixa:** `0.19.1` era a mais recente em 2026-12-16 (`npm view @bitbonsai/mcpvault version`). Fixar evita que uma atualização rode código novo sem você ver. Para atualizar, rode `claude mcp remove obsidian --scope user` e adicione de novo com o novo número. O pacote não foi auditado pelo autor deste template.
- **Como testar de verdade:** `claude mcp list` mostra `Connected` mesmo com o caminho errado, porque só verifica se o processo sobe. Abra uma sessão **nova** do `claude`, em outra pasta, e peça "liste as pastas do meu vault". Se der erro `ENOENT`, o caminho está errado: confira com `dir` (Windows) ou `ls`.
- **Risco do escopo `user`:** qualquer sessão, em qualquer projeto, passa a poder ler e escrever o vault. Veja [SECURITY.md](SECURITY.md).

### Passo 10 — (Opcional) Regra global para o Claude usar o vault

O `CLAUDE.md` do vault só é lido dentro da pasta. Para valer em qualquer pasta, crie o arquivo global:

- Windows: `$HOME\.claude\CLAUDE.md` (crie a pasta `.claude` se não existir)
- Linux/macOS: `~/.claude/CLAUDE.md`

```markdown
## Vault Obsidian (MCP `obsidian`)
- Se eu citar um projeto ou pedir para continuar um trabalho anterior, leia `01-Projetos/<projeto>/_index.md` no vault antes de agir.
- Só grave no vault quando eu disser "salve o contexto"; informe o caminho gravado.
- Antes de gravar no vault, leia o `CLAUDE.md` da raiz do vault e siga o formato de notas (frontmatter) e as regras dele.
- Nunca grave credenciais ou tokens no vault.
```

Feche e reabra o `claude` depois de criar o arquivo. Teste perguntando "quais regras você carregou do meu CLAUDE.md?".

### Passo 11 — Salvar e retomar contexto

- **Salvar:** no fim de uma sessão, diga "salve o contexto". O Claude grava ou atualiza o `_index.md` do projeto (ou uma nota em `05-Diario/`) com decisões, estado atual, próximos passos e o que **não** foi verificado, e informa o caminho.
- **Retomar:** numa sessão nova, diga "continue o projeto X". O Claude lê o `_index.md` do projeto antes de agir.

Mantenha as notas curtas: resumo no `_index.md` e detalhes em notas separadas ligadas por `[[wikilink]]`. Notas muito longas gastam contexto toda vez que são lidas.

## Convenções das notas

Pastas:

| Pasta | Conteúdo |
|---|---|
| `00-Inbox/` | Captura rápida, para triar depois (novas notas nascem aqui) |
| `01-Projetos/` | Uma subpasta por projeto, com um `_index.md` |
| `02-Estudos/` | Notas de estudo por tema |
| `03-Labs/` | Registros de laboratório: comandos, saída, conclusão |
| `04-Referencias/` | Cheatsheets, glossário, links |
| `05-Diario/` | Notas diárias `AAAA-MM-DD.md` |
| `99-Templates/` | Templates (o Obsidian insere pelo plugin Templates) |
| `99-Anexos/` | Imagens e arquivos anexados |

Frontmatter das notas:

```yaml
---
tipo: estudo | lab | projeto | decisao | referencia | diario
status: rascunho | revisado | consolidado
evidencia: lido | inferido | executado | testado | nao-verificado
tags: []
criado: AAAA-MM-DD
---
```

O campo `evidencia` registra o quanto o conteúdo foi confirmado. As regras do `CLAUDE.md` proíbem marcar `executado` ou `testado` sem o comando e a saída registrados na nota. Nomes de arquivo ficam em minúsculas, sem acento e com hífens (`vlan-trunking-8021q.md`).

Para suas próprias regras (idioma, tom, estilo), use a seção "Suas regras pessoais" do `CLAUDE.md`.

## Padronização de nomes (opcional)

A Action `.github/workflows/normalize-names.yml` corrige nomes de notas fora do padrão e reescreve os `[[wikilinks]]` (o texto exibido é mantido por alias: `[[redes-basicas|Redes Básicas]]`). É determinística, sem IA.

**Ela começa em modo simulação**: só gera um relatório no resumo da execução. Para ativá-la:

1. **Teste a simulação.** Em **Actions > Normalizar nomes de notas > Run workflow**, com `apply = false`. Leia o relatório.
2. **Teste a aplicação uma vez**, rodando manualmente com `apply = true`.
3. **Ative o modo automático.** Em **Settings > Secrets and variables > Actions > Variables**, crie a variável `NORMALIZE_APPLY` com o valor `true`. A Action passa a rodar de hora em hora.

Regras de segurança do script:
- Ignora `README.md`, `CLAUDE.md`, `_index.md`, notas diárias, notas "Sem título" e as pastas `.obsidian`, `99-Templates` e `99-Anexos`.
- Só renomeia notas cuja última alteração tenha **mais de 1 hora**, para não renomear algo que você ainda está escrevendo.
- Nunca sobrescreve um arquivo; em colisão ou nome ambíguo, pula e lista no relatório.
- **Disjuntor:** com mais de 50 renomes numa rodada, aborta sem alterar nada.
- **Backup antes de aplicar:** tag `backup/pre-normalize-AAAAMMDD-HHMMSS` e branch `backup`.
- **Desfazer:** `git revert <commit "normaliza nomes">` ou restaurar a partir da tag.

Limitação: só reescreve `[[wikilinks]]`, não links Markdown `[texto](arquivo.md)`.

A Action usa o `GITHUB_TOKEN` que o próprio GitHub fornece a cada execução. Você não precisa criar token nenhum. Se o push falhar com `403`, vá em **Settings > Actions > General > Workflow permissions** e marque **Read and write permissions**.

## Conflitos entre máquinas

- **Conflito de conteúdo:** o `.gitattributes` (`*.md merge=union`) faz o Git manter as linhas dos dois lados quando a mesma região é editada. Nada se perde, mas pode sobrar texto duplicado para você limpar. No celular isso não vale.
- **Conflito de nome:** se a mesma nota foi renomeada em duas máquinas para nomes diferentes, o pull dá `CONFLICT (rename/rename)`. No Git Bash, dentro do vault:

  ```bash
  bash scripts/resolve-name-conflicts.sh
  ```

  O script cria a branch local `backup-local-<data>`, desfaz o renome local e faz o merge. Sobra o nome do remoto, com a sua edição preservada. Ele recusa rodar com alterações não commitadas. O plugin Git **não** chama esse script sozinho: se o conflito acontecer, você roda à mão.

Testes dos scripts: `python3 -m unittest discover -s tests` e `bash tests/test_resolve_name_conflicts.sh`.

## Limitações conhecidas

- Sem sincronização automática confiável no celular com este desenho. Para o celular, considere o Obsidian Sync (pago) ou use-o só para leitura.
- O Claude.ai na web e no celular **não** acessa o vault. Isso exigiria um servidor MCP remoto em HTTPS, que este template não inclui e que aumenta bastante a superfície de ataque.
- O Claude não lê o vault sozinho nem grava contexto sozinho.
- Os testes automatizados rodaram em Linux. O uso em Windows foi validado manualmente.

## Solução de problemas

| Sintoma | Causa provável | O que fazer |
|---|---|---|
| `claude mcp list` mostra `Connected`, mas dá `ENOENT` ao usar | O caminho do vault no MCP está errado | `claude mcp remove obsidian --scope user` e adicione de novo com o caminho real |
| Nota chamada `nome.md.md` | Você digitou `.md` ao nomear | Renomeie sem a extensão |
| Clone não sincroniza / `.git` quebrado | Pasta dentro do OneDrive ou Dropbox | Mova o clone para fora, por exemplo `C:\dev` |
| Plugin Git não envia | Git sem login no GitHub | Refaça o [passo 3](#passo-3--autenticar-o-git-no-github) |
| A Action não renomeou a nota | Ela tem menos de 1 hora, ou o modo está em simulação | Espere, ou veja o relatório na aba Actions |
| `403` no push da Action | O repositório só permite leitura ao token | Settings > Actions > General > **Read and write permissions** |
| O Claude ignora as regras | `claude` foi aberto fora do vault e não há `CLAUDE.md` global | Siga o [passo 10](#passo-10--opcional-regra-global-para-o-claude-usar-o-vault) e abra uma sessão nova |

## Segurança

Resumo, com detalhes em [SECURITY.md](SECURITY.md):
- Mantenha o vault **privado** e nunca grave credenciais nas notas.
- Conteúdo colado de fora (web clipper, artigos) pode conter instruções para o Claude. Trate como dado não confiável.
- O MCP é um pacote de terceiros com acesso de escrita ao vault. Fixe a versão.
- O plugin Git é de terceiros. Instale pelo catálogo oficial do Obsidian.

## Para quem mantém o template

- Marque o repositório como template: **Settings > General > Template repository**. Sem isso, o botão **Use this template** não aparece.
- O workflow tem uma trava (`github.repository != ...`) para não rodar no próprio template. Se você renomear o repositório do template, atualize essa condição.

## Licença

MIT. Veja [LICENSE](LICENSE).
