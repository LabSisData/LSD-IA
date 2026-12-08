# LSD IA

Ponte privada do Ollama no Ubuntu para o LSD-SITE. O portal oferece assistência pública na home e consultas autorizadas no Perfil, com respostas incrementais e histórico. Reutiliza o modelo local `assistente-lsd`; não instala outro modelo nos computadores.

## Instalação e atualização

Clone este repositório nas duas máquinas com acesso autorizado ao GitHub. Execute na pasta `LSD-IA`:

| Onde | Comando |
| --- | --- |
| Ubuntu com o Ollama e o modelo `assistente-lsd` | `bash scripts/atualizar.sh ubuntu` |
| Servidor do LSD, após aparecer “Túnel ativo” | `bash scripts/atualizar.sh servidor` |
| Servidor, só para verificar sem deploy | `bash scripts/atualizar.sh verificar` |

Se estiver aberto um túnel antigo que usa as mesmas portas, encerre-o antes de iniciar o modo `ubuntu`. Deixe a janela do modo `ubuntu` aberta. Ela pergunta host e porta SSH; use o mesmo endereço e credencial usados para administrar o servidor. O modo `servidor` exige a autorização habitual para usar Docker e instalar o serviço local. Ele chama o atualizador existente do LSD-SITE **somente depois** de o Ollama responder através do contêiner. O atualizador conserva a rotina de backup e rollback do portal. Não misture comandos entre os dois computadores.

Antes do modo `servidor`, atualize também o clone do LSD-SITE para a `main` com o assistente integrado. Para atualizar novamente esta ponte, use o mesmo comando na respectiva máquina. O script tenta um `git pull --ff-only`; não apaga alterações locais. Se o Ubuntu reiniciar ou a conexão SSH cair, rode o modo `ubuntu` novamente. O retransmissor do servidor é o `lsdia-relay` e reinicia com o servidor. A operação não abre portas públicas da infraestrutura; visitantes usam exclusivamente a API HTTPS de assistência pública do portal. Consultas internas e histórico persistente exigem login.

## Configuração

Padrões: usuário SSH `suporte`, clone do portal em `~/LSD-SITE`, Docker `bridge` em `172.17.0.1`. O script para se esse gateway mudar. Opcional: `LSDIA_HOST`, `LSDIA_SSH_PORTA`, `LSDIA_SSH_USUARIO` e `LSDIA_PORTAL_DIR`. Nenhuma credencial vai ao Git. O segredo é criado uma vez no Ubuntu e enviado pelo SSH para um arquivo privado do servidor, sem aparecer no terminal.

## Teste final

Em outro computador, abra a home e clique em Assistência LSD sem login. Verifique resposta incremental, interrupção e uma segunda pergunta na mesma conversa. Depois faça login, abra o assistente no Perfil e teste `Quantos membros estão cadastrados?`. Confirme que uma conta não acessa o histórico de outra e que o chat público não revela dados de membros. O ESP32 e o cliente de desktop ficam para outra etapa.

## Consultas aos dados do LSD-SITE

O código do chat e das consultas é versionado no próprio LSD-SITE. `servidor/preparar_consultas.py` valida a sintaxe e o registro separado dos contextos público e autenticado, sem sobrescrever o código do portal. A ponte não recebe uma cópia do banco de produção. A preparação do histórico é aditiva e preserva as tabelas existentes.

As consultas internas usam o usuário autenticado do portal e são respondidas diretamente pelo backend, sem enviar os resultados ao Ollama nem persistir resultados restritos no histórico de conversas gerais. Funcionam mesmo se o modelo estiver indisponível. As respostas informam fonte, escopo e horário. Perguntas públicas sobre liderança, equipe, apresentação e catálogo de projetos também são respondidas pelo portal, com indicação da fonte publicada, sem depender do modelo. Nomes, funções e selos vêm exclusivamente da equipe pública da home; e-mails, contatos, bios e cadastros privados não entram no contexto. Perguntas gerais continuam usando a ponte privada.

Primeiras perguntas disponíveis:

- `Quantos membros estão cadastrados?` e `Liste os membros.`
- `Quantos projetos temos?` e `Liste os projetos em desenvolvimento.`
- `Quais são meus projetos?` e `Quantos meus projetos em produção?`
- `Quem participa do projeto NOME?` e `Quantos membros tem o projeto NOME?`
- `Qual o status do projeto NOME?`
- `Quais documentos do projeto NOME?` e `Quantos documentos tem o projeto NOME?`
- `Mostre meu perfil.`

Use o nome completo ou slug do projeto. Projetos próprios incluem participação e liderança, sem duplicação. Listas mostram até 50 registros e avisam quando são parciais; contagens usam todos os registros do escopo. Documentos seguem `Project.to_dict(viewer=usuario)`: somente os documentos públicos ou autorizados para o líder/administrador. A contagem de documentos é sempre a quantidade visível ao usuário, sem revelar quantidades restritas. O perfil consultado é exclusivamente o da sessão; campos de usuário/permissão enviados pelo navegador não são utilizados.

Esta etapa consulta cadastros e metadados do portal, não o conteúdo dos anexos nem bancos de sistemas como o Siena. Membros cadastrados não são sinônimo de alunos ativos. Filtros/perguntas não implementados recebem orientação, sem inventar números ou ignorar filtros. O banco de produção não deve ser copiado para o Ubuntu.

## Código e operação

No LSD-SITE, consulte `docs/ASSISTENTE-LSD.md` e `docs/INFRA-ASSISTENTE.md` para os contratos HTTP, armazenamento do histórico, exemplos opcionais de Docker/proxy e validação. A ponte operacional canônica é `assistente/ponte.py` do LSD-IA; `tools/assistente_lsd_bridge.py` do portal é uma cópia legada para desenvolvimento e testes, com o mesmo prompt, mas sem todas as melhorias operacionais. Não substitua a ponte canônica pela cópia legada. O Ollama escuta apenas em loopback, e seu token nunca vai ao navegador. O fluxo privado continua usando SSH e a allowlist do contêiner do portal.

## Evolução e operação opcional

Consulte [EVOLUCAO.md](EVOLUCAO.md) para limites configuráveis, fila, testes, serviço de reconexão opcional no Ubuntu e pendências. O modo manual continua disponível.

Para diagnóstico operacional somente leitura no servidor, execute `bash scripts/atualizar.sh diagnostico` após atualizar o clone. A ponte atualizada oferece métricas privadas agregadas; consulte a etapa 2 em [EVOLUCAO.md](EVOLUCAO.md).

O prompt `geral-v2` orienta respostas de propósito geral e separa conhecimento geral de fatos específicos do laboratório. Consulte a revisão de conversação geral em [EVOLUCAO.md](EVOLUCAO.md).

Respostas completas: os padrões de geração são `LSDIA_MAX_TOKENS=1024` e `LSDIA_CONTEXTO_TOKENS=8192`. Podem ser reduzidos no ambiente do Ubuntu conforme a capacidade do hardware. O diagnóstico privado informa os valores efetivos; consulte [EVOLUCAO.md](EVOLUCAO.md).
