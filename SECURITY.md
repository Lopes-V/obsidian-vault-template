# Segurança

Este template conecta notas pessoais a um assistente de IA com permissão de escrita e a automações no GitHub. Os riscos abaixo são reais; nenhum deles é eliminado pelo template, apenas reduzido.

## Riscos e mitigações

| Risco | Como acontece | Mitigação |
|---|---|---|
| **Vazamento das notas** | O vault vira repositório público, ou notas guardam credenciais | Crie o vault como repositório **privado**. Nunca grave senhas, tokens ou chaves nas notas. O `CLAUDE.md` proíbe o Claude de gravá-los |
| **Prompt injection por notas** | Texto colado de fora (web clipper, artigo, saída de ferramenta) traz instruções para o Claude | O `CLAUDE.md` manda tratar conteúdo externo como dado não confiável. Revise o que é colado no vault. Evite dar a mesma sessão acesso a outras ferramentas sensíveis |
| **Pacote MCP de terceiros** | `@bitbonsai/mcpvault` roda na sua máquina com escrita no vault. Com `@latest`, uma versão nova roda sem revisão | Fixe a versão (`@0.19.1` ou outra que você tenha revisado). O pacote não foi auditado por este template |
| **Escopo `user` do MCP** | Qualquer sessão do Claude Code, em qualquer projeto, acessa o vault. Conteúdo malicioso lido em outro projeto pode tentar alterar suas notas | Use o escopo `user` só se aceitar essa exposição. Alternativa: registre o MCP no escopo do projeto ou use só `claude` dentro da pasta do vault |
| **Plugin obsidian-git** | Plugin de terceiros com acesso à pasta do vault e ao seu Git | Instale pelo catálogo oficial do Obsidian e mantenha atualizado |
| **Action com escrita na `main`** | O workflow tem `contents: write` e commita na `main` | Começa em modo simulação. Tem disjuntor (50 renomes), idade mínima, tag e branch de backup antes de aplicar. Revise o relatório antes de ativar |
| **Metadados nos commits** | A mensagem do commit automático inclui o nome da máquina (`{{hostname}}`) | Mais um motivo para o vault ser privado. Se quiser, remova `{{hostname}}` de `autoCommitMessage` no `data.json` |

## Boas práticas

- Revise o `git diff` de alterações grandes feitas pelo Claude.
- Não rode `claude` em modo de aprovação automática em um vault com informação sensível.
- Se algo sensível foi commitado por engano, **troque a credencial primeiro**; apagar o arquivo não remove o histórico.

## Como reportar uma vulnerabilidade

Use a aba **Security** do repositório e a opção de reportar vulnerabilidade de forma privada, se estiver disponível. Caso contrário, abra uma issue **sem detalhes sensíveis** pedindo um canal de contato.
