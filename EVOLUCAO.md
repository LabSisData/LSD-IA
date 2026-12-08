# Evolução do LSD-IA

## Alterações desta etapa

- Mantido o contrato HTTP da ponte (Bearer token, JSON e streaming NDJSON).
- Fila de admissão limitada, com espera configurável e HTTP 429 quando não houver capacidade. A fila não é FIFO garantida.
- Limites de geração, fila e contexto configuráveis com validação na inicialização. A concorrência padrão permanece em uma geração para evitar sobrecarga do hardware.
- Logs operacionais de início, recusa e duração, sem prompts, respostas, histórico, token ou traceback.
- Metadados de capacidade em /status, mantendo o campo disponivel existente.
- Unidade systemd de usuário opcional para o Ubuntu, com reconexão e autenticação SSH não interativa. O fluxo manual continua disponível.
- Testes unitários HTTP e de configuração usando gerador simulado; workflow de sintaxe e testes sem Ollama, credenciais ou servidor de produção.

## Configuração da ponte (ambiente do Ubuntu)

| Variável | Padrão | Intervalo |
| --- | --- | --- |
| LSDIA_MAX_GERACOES | 1 | 1–4 |
| LSDIA_MAX_FILA | 1 | 0–8 |
| LSDIA_ESPERA_FILA | 10 segundos | 0–30 |
| LSDIA_MAX_TOKENS | 1024 (desde a revisão de respostas completas) | 64–2048 |
| LSDIA_CONTEXTO_TOKENS | 8192 (desde a revisão de respostas completas) | 2048–16384 |

A fila é local à ponte; o LSD-SITE mantém seus próprios limites e o relay mantém seu limite de conexões. A espera da fila consome parte do timeout total percebido pelo portal. Aumentar concorrência ou contexto pode elevar muito o uso de RAM/VRAM; teste primeiro com uma geração. O modo verificar existente não comprova geração, cancelamento nem a capacidade real.

## Serviço automático opcional no Ubuntu

Pré-requisitos: Bash 5.1+, systemd de usuário, clone em ~/LSD-IA (ou ajuste os caminhos da unidade), Ollama com assistente-lsd disponível, SSH por chave autorizado pelo administrador, chave de host já conferida e registrada em known_hosts. O serviço não cria chaves nem desativa verificação de host. Encerre o túnel manual antes de ativá-lo.

1. Crie ~/.config/assistente-lsd/ubuntu.env com permissão 600 (substitua o host por aquele autorizado):
   ```ini
   LSDIA_HOST=HOST_AUTORIZADO
   LSDIA_SSH_PORTA=22
   LSDIA_SSH_USUARIO=suporte
   ```
   As variáveis da tabela podem ser adicionadas ao mesmo arquivo. Não coloque o token nele; o script mantém o segredo privado existente.
2. Execute:
   ```bash
   mkdir -p ~/.config/systemd/user
   install -m 644 ~/LSD-IA/ubuntu/lsdia-ponte.service ~/.config/systemd/user/lsdia-ponte.service
   systemctl --user daemon-reload
   systemctl --user enable --now lsdia-ponte.service
   systemctl --user status lsdia-ponte.service
   journalctl --user -u lsdia-ponte.service -n 50
   ```
3. Quando o túnel estiver ativo, execute no servidor o modo servidor conforme o README. Se desejar iniciar o serviço sem sessão de usuário, solicite ao administrador a habilitação de linger.
4. Atualizações devem ser explícitas: pare o serviço, atualize o clone com git pull --ff-only e inicie novamente. O serviço não executa git pull a cada reconexão.

Para voltar ao modo manual: systemctl --user disable --now lsdia-ponte.service e siga o README. A unidade não é instalada automaticamente. Não execute os dois modos juntos.

## Validação antes de produção

- No clone: bash -n scripts/atualizar.sh, python3 -m compileall -q assistente servidor tests e python3 -m unittest discover -s tests -v.
- Confira a execução do GitHub Actions no PR.
- Em ambiente autorizado, valide o túnel e as respostas reais; simule queda de conexão e reinício do serviço; teste fila, cancelamento e duas sessões distintas; confirme que o chat público não revela dados privados.
- O ambiente de produção não foi acessado nesta etapa. Os testes simulados não substituem os testes integrados.

## Pendências e próximas etapas

- Medir latência, vazão, memória, concorrência e comportamento sob carga real; ajustar limites do portal e relay em conjunto.
- Garantir cancelamento ponta a ponta, deadlines coerentes, métricas e observabilidade no portal/relay; a disponibilidade do modelo deve ser separada da disponibilidade das consultas.
- Reduzir privilégios do relay sem conceder acesso amplo ao socket Docker; rever arquitetura da allowlist e substituição de endereços fixos. Não foi alterado nesta etapa.
- Versionar a integração de configuração diretamente no LSD-SITE e remover a necessidade de editar o atualizador local; estudar rollback integrado.
- Adicionar testes de integração para autorização, isolamento de históricos, túnel, deploy, consultas e cancelamento.
- Melhorar a interface (Markdown, blocos de código, edição/regeneração, anexos).
- Implementar RAG com autorização por documento, fontes e política de retenção.
- Implementar ferramentas com permissões mínimas, confirmação para ações de escrita e auditoria; depois, orquestração multiagentes.
- Avaliar voz, imagens, desktop e ESP32. Nenhum desses recursos foi implementado nesta etapa.

## Etapa 2 — Observabilidade e diagnóstico

- Endpoint privado GET /metricas autenticado com o mesmo token da ponte; contadores por processo, sem histórico, prompts, respostas ou identificadores de usuários.
- /status distingue Ollama acessível de modelo cadastrado e disponível para seleção. Não é uma prova de inferência bem-sucedida.
- Contadores: entradas válidas/inválidas (após autenticação), aguardando/ativas, recusas por fila/timeout, conclusões, falhas, desconexões detectadas, duração e espera médias, uptime. As médias são agregadas, não percentis; os dados reiniciam com o processo.
- Novo modo somente leitura no servidor: `bash scripts/atualizar.sh diagnostico`. Verifica o relay e consulta a ponte a partir do contêiner autorizado, sem geração, deploy, git pull ou impressão do token. Saída JSON; código 0 indica modelo listado, 1 falha de comunicação/configuração e 2 modelo indisponível. Uma ponte antiga pode retornar metricas: null.
- Testes adicionados de autenticação, estado do Ollama, métricas sem conteúdo e diagnóstico compatível com versões anteriores.

Para disponibilizar as métricas, atualize/reinicie a ponte no Ubuntu conforme o modo de operação escolhido na etapa 1. O comando de diagnóstico exige o clone atualizado também no servidor. Não publica endpoints externos e não exige alteração do LSD-SITE. A coleta contínua ou painel administrativo ainda não foi implementada.

Pendências desta etapa: validar em produção o túnel, o diagnóstico e o comportamento sob carga; criar séries temporais e alertas, métricas do relay e do portal, verificar cancelamento real e definir limites de latência. As desconexões só são contabilizadas quando detectadas pela ponte, não constituindo garantia de cancelamento do Ollama. As demais pendências de RAG, interface, ferramentas e agentes permanecem.

## Etapa 3 — Experiência de conversação

Implementação no [LSD-SITE, commit 50654ee](https://github.com/LabSisData/LSD-SITE/commit/50654ee2a52c9c58c27c788565f87b3509f1590b), branch main.

- Formatação local de respostas concluídas e restauradas: títulos, negrito, itálico, listas, código inline e blocos de código com cópia.
- Cópia de resposta integral e reutilização de perguntas no compositor, com proteção de rascunho.
- Estilos para desktop, balão público e temas existentes; streaming e respostas interrompidas permanecem texto literal.
- Sem HTML executável, links ou imagens interpretados a partir da resposta do modelo. As fontes institucionais já validadas continuam independentes.
- Testes Node para texto hostil, cópia, formatação e preservação do histórico. Sem mudança de API, banco, modelo ou dependências.

Reutilizar uma pergunta cria apenas um rascunho; ao enviá-lo, uma nova mensagem é criada. Edição de mensagens históricas e regeneração substitutiva ainda precisam de suporte transacional e testes de autorização. Também faltam anexos, RAG e renderização Markdown mais completa (tabelas, listas aninhadas e links validados, se necessários).

Documentação específica: [LSD-SITE/docs/ASSISTENTE-LSD.md](https://github.com/LabSisData/LSD-SITE/blob/main/docs/ASSISTENTE-LSD.md). A validação deve incluir o workflow do LSD-SITE e testes reais de navegador após atualização autorizada do portal. Nenhum deploy foi executado nesta etapa.

## Etapa 4 — Base de conhecimento (primeira versão extrativa)

Implementada no LSD-SITE: [busca documental](https://github.com/LabSisData/LSD-SITE/commit/eacc7b49e7e49011803bec8144c5e2a5244d5b7a) e [CI focada](https://github.com/LabSisData/LSD-SITE/commit/b84753c5a11f459f78433298c65e49079ceb5ac7).

- No Perfil autenticado, usar: `Buscar nos documentos do projeto NOME: TERMO`.
- Busca lexical em arquivos TXT, MD, CSV e JSON UTF-8, até 256 KiB cada, limitada aos primeiros 30 candidatos do projeto e quatro trechos ranqueados. Inclui título, ID e linha como referência.
- Verifica a política de download antes da leitura de cada arquivo, incluindo referências compartilhadas com o feed; rejeita links simbólicos, arquivos binários e caminhos inválidos.
- Não encaminha conteúdo ao Ollama, não persiste resultados no histórico autenticado e não permite busca pelo chat público.
- Testes unitários de autorização antes da leitura, arquivos inválidos, ordenação, limite e roteamento do comando. Workflow independente também valida a interface da etapa 3.

A etapa é recuperação extrativa, ainda não RAG generativo completo. Faltam PDF/OCR, DOCX, embeddings, índice com atualização e revogação, síntese com fontes e validação real de isolamento e carga. Nenhum deploy foi executado. A CI geral anterior do LSD-SITE registrou falhas de autenticação, cache/imagens/scripts da home, layout natalino e Lighthouse (mediana 86, piso 90); não foram corrigidas nesta etapa e precisam de investigação separada. O workflow focado não substitui a CI geral.

Documentação de uso: [ASSISTENTE-LSD.md](https://github.com/LabSisData/LSD-SITE/blob/main/docs/ASSISTENTE-LSD.md).

## Revisão de conversação geral — etapa 1: roteamento de intenção

A etapa de ferramentas/MCP foi adiada para priorizar qualidade de conversação. Implementação em [LSD-SITE, commit e197b89](https://github.com/LabSisData/LSD-SITE/commit/e197b898f02340c3f3c81d873368609f9113d3e3), na main.

- Removido o bloqueio genérico baseado em palavras isoladas (senha, email, documento, permissões etc.) e o fallback que capturava perguntas gerais começando por "quem", "quais" ou "quantos".
- Novo roteamento heurístico baseado em escopo institucional, objeto, alvo e intenção explícita de acesso a dados protegidos.
- Consultas públicas conhecidas e consultas locais autorizadas continuam prioritárias. Perguntas gerais são encaminhadas à ponte Ollama. Pedidos restritos e filtros institucionais não suportados continuam com resposta controlada.
- Nenhuma ampliação de permissões, nenhum dado privado adicional enviado ao modelo. Consultas locais não são persistidas nem encaminhadas à ponte. A classificação é heurística, não uma barreira de segurança.
- Testes com perguntas de matemática, história, geografia, programação, segurança e documentos, além de regressões HTTP e de privacidade. CI focada ampliada.

Limitações: a qualidade das respostas depende do modelo instalado; ainda não há navegação web, classificação semântica, alteração de prompt ou de limites de geração. Não foi realizado deploy ou teste com Ollama real. A CI geral do portal possui falhas anteriormente registradas, independentes do escopo desta revisão, que continuam pendentes de investigação.

Próximas revisões: prompt de propósito geral, histórico contextual, orçamento de tokens, recuperação institucional por relevância e avaliação do modelo real. Consulte [ASSISTENTE-LSD.md](https://github.com/LabSisData/LSD-SITE/blob/main/docs/ASSISTENTE-LSD.md).

Correção de regressão: [commit 45a9e5c](https://github.com/LabSisData/LSD-SITE/commit/45a9e5c286baac547c2f00d078b3e75133bbb658) distingue referências genéricas a usuários de software de cadastros institucionais; a primeira execução da CI focada detectou esse falso positivo.

## Revisão de conversação geral — etapa 2: prompt de propósito geral

- Prompt versionado `geral-v2` em `assistente/ponte.py`, com instruções de resposta para conhecimentos gerais, estudos, matemática, ciências, escrita, idiomas e programação.
- Prioriza resposta direta, explicação proporcional, exemplos, idioma solicitado, continuidade do assunto e reconhecimento de incertezas.
- Distingue conhecimento geral de fatos institucionais: afirmações específicas do LSD exigem evidência pública da requisição. Mantém proteção de registros, credenciais e contatos; perguntas conceituais sobre segurança continuam legítimas.
- Explicita ausência de navegação, ferramentas e execução de comandos. Histórico e contexto continuam dados sem autoridade de sistema.
- Testes capturam o payload enviado ao Ollama, com resposta simulada, verificando escopo, papéis, isolamento do contexto, preservação da pergunta e configurações existentes.

A ponte de produção é a do LSD-IA; o prompt também será mantido na ponte legada do LSD-SITE. Limites de saída e contexto (256 e 4096 tokens por padrão), modelo instalado, concorrência, HTTP e histórico permanecem inalterados nesta revisão. A alteração de prompt não garante obediência, precisão ou desempenho do modelo real. Validação com inferência local e revisão de memória/tokens continuam pendentes. Não houve deploy.

## Revisão visual — interface LSD-IA v6

Alterações na main do [LSD-SITE, commit 12bb8be](https://github.com/LabSisData/LSD-SITE/commit/12bb8be7cc35d13fb3d23f191d848c5f89ae5c69).

- Cabeçalho LSD-IA, ícone local e identidade azul-marinho/amarelo, respostas abertas, perguntas em balões, fontes e ações mais discretas.
- Diálogo autenticado maior, balão público ampliado e ancorado no mascote, adaptação móvel e temas claro/escuro.
- Compositor integrado com botão de envio, contador de 1.000 caracteres e ação de parar a geração; sugestões no perfil.
- Cache CSS/JS v6, sem bibliotecas externas; preservados streaming, histórico, permissões, Markdown seguro e contrato HTTP.
- Testes de contador e verificações de navegador acrescentados. Deploy e conferência visual em produção pendentes.

Documentação de interface: [ASSISTENTE-LSD.md](https://github.com/LabSisData/LSD-SITE/blob/main/docs/ASSISTENTE-LSD.md).

## Revisão de conversação geral — respostas mais completas

A ponte canônica passa a solicitar ao Ollama até 1.024 tokens de saída (antes 256) e janela de contexto de 8.192 tokens (antes 4.096). Os parâmetros permanecem configuráveis por `LSDIA_MAX_TOKENS` (64–2048) e `LSDIA_CONTEXTO_TOKENS` (2048–16384).

O diagnóstico privado informa `max_tokens` e `contexto_tokens`. Testes verificam padrões, configuração alternativa, streaming de respostas longas e leitura dos limites no diagnóstico.

O limite de 16.000 caracteres de resposta, 1.000 caracteres de pergunta, histórico de até 12 mensagens/4.000 caracteres, contexto público de 4.000 caracteres, concorrência, timeout de leitura de 180 s e prazo total da ponte de 220 s continuam inalterados. Uma janela maior não significa, por si só, mais memória de conversa ou saída sempre completa.

Em Ubuntu com túnel manual, após encerrar a execução antiga e atualizar o clone, execute `bash scripts/atualizar.sh ubuntu`. Para reduzir consumo em caso de lentidão ou falta de memória, use `LSDIA_MAX_TOKENS=512 LSDIA_CONTEXTO_TOKENS=4096 bash scripts/atualizar.sh ubuntu`; para serviço automático, ajuste os parâmetros no EnvironmentFile existente e reinicie a unidade. Valores efetivos podem ser conferidos com o diagnóstico no servidor após atualizar o clone LSD-IA.

Sem alteração de modelo, deploy ou medição real de RAM/VRAM, latência e qualidade nesta entrega. Aumentar contexto e saída pode elevar a latência e o consumo; avaliar no hardware.
