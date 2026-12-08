# LSD IA

Ponte do Ollama no Ubuntu, ligação privada com o servidor e atualização do Assistente no **Perfil do LSD-SITE**. A interface fica no portal existente; não há outro site público nem outro modelo instalado nos PCs.

## Instalação e atualização

Clone este repositório nas duas máquinas com acesso autorizado ao GitHub. Execute na pasta `LSD-IA`:

| Onde | Comando |
| --- | --- |
| Ubuntu com o Ollama e o modelo `assistente-lsd` | `bash scripts/atualizar.sh ubuntu` |
| Servidor do LSD, após aparecer “Túnel ativo” | `bash scripts/atualizar.sh servidor` |
| Servidor, só para verificar sem deploy | `bash scripts/atualizar.sh verificar` |

Se estiver aberto um túnel antigo que usa as mesmas portas, encerre-o antes de iniciar o modo `ubuntu`. Deixe a janela do modo `ubuntu` aberta. Ela pergunta host e porta SSH; use o mesmo endereço e credencial usados para administrar o servidor. O modo `servidor` exige a autorização habitual para usar Docker e instalar o serviço local. Ele chama o atualizador existente do LSD-SITE **somente depois** de o Ollama responder através do contêiner. O atualizador conserva a rotina de backup e rollback do portal. Não misture comandos entre os dois computadores.

Para atualizar novamente, use o mesmo comando na respectiva máquina. O script tenta um `git pull --ff-only`; não apaga alterações locais. Se o Ubuntu reiniciar ou a conexão SSH cair, rode o modo `ubuntu` novamente. O retransmissor do servidor é o `lsdia-relay` e reinicia com o servidor. A operação não abre portas públicas; o acesso é pelo HTTPS e login do LSD-SITE.

## Configuração

Padrões: usuário SSH `suporte`, clone do portal em `~/LSD-SITE`, Docker `bridge` em `172.17.0.1`. O script para se esse gateway mudar. Opcional: `LSDIA_HOST`, `LSDIA_SSH_PORTA`, `LSDIA_SSH_USUARIO` e `LSDIA_PORTAL_DIR`. Nenhuma credencial vai ao Git. O segredo é criado uma vez no Ubuntu e enviado pelo SSH para um arquivo privado do servidor, sem aparecer no terminal.

## Teste final

Em outro computador, abra o site do LSD, faça login e vá ao Perfil. Peça uma explicação curta para testar o modelo e pergunte pela equipe para testar a consulta pública. Sem conta autorizada, a rota responde com acesso negado. O ESP32 e o cliente de desktop ficam para outra etapa.
