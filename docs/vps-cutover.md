# Cutover do PandaPointsBot no VPS

Este é o bot público do PandaPoints rodando como telegramBot no PM2, não o Panda Home Bot. O arquivo antigo do VPS não é uma revisão deste Git. Não o importe no repositório nem mostre seu conteúdo, arquivos de ambiente, dumps ou logs brutos: contém material com formato de credencial.

## Preparação sem tocar no bot ativo

1. Publicar a revisão pelo fluxo humano de release. Fixar e registrar o SHA que será instalado; não instalar a partir de uma cópia local não publicada. Clonar em diretório de release separado, como o mesmo usuário de serviço do PM2 e sem modificar o diretório antigo. Conferir SHA e árvore Git limpa.
2. Criar .venv no diretório novo com Python 3.9 ou superior compatível e instalar requirements.txt. Executar .venv/bin/python -m unittest discover -s tests -v e .venv/bin/python -m pip check. O PM2 usa o Python desse venv e a pasta que contém ecosystem.config.js; não precisa de root nem de PM2 separado.
3. O bot carrega somente o .env da própria pasta, sem sobrescrever variáveis do processo. Manter TELEGRAM_BOT_TOKEN fora do Git e dos metadados do PM2. Criar .env com permissão 0600, usando terminal privado/cofre, sem incluir valor em comandos, mensagens ou histórico. O segredo de produção atual deve ser rotacionado, não transplantado do código antigo. Usar token descartável ou fictício na preparação e rodar .venv/bin/python bot.py --check-config para validar formato/configuração sem Telegram, RPC ou polling. Não fazer polling com o token de produção enquanto a instância antiga estiver ativa.

## Virada (autorização separada)

1. Confirmar janela e preparar reversão antes de revogar o token antigo. A rotação no BotFather é humana; isso interrompe o bot antigo. Não compartilhe o novo token no chat. Atualizar .env privado no host e verificar novamente com --check-config, sem imprimir conteúdo.
2. Parar apenas telegramBot e garantir que há um só processo de polling. Substituir apenas a entrada dele no PM2 pela configuração da revisão nova; não reiniciar o VPS, pp ou price-poller. Não habilitar watch nem passar o token via linha de comando. Se o watchdog externo puder reiniciar essa entrada, coordenar a janela para evitar que subam duas instâncias.
3. Verificar estado PM2 e ausência de erros/409. Em chat privado autorizado ou grupo separado de teste, verificar /hello, /contract, /site, /price_bnb, /price_pbrl e a indicação da hora em UTC. Testar a regra de endereços em grupo de teste com administrador e membro comum; ela não deve apagar mensagens em chat privado. Só salvar o estado PM2 após aprovar, confirmando o SHA e a saúde dos demais serviços.
4. Se falhar, reverter somente telegramBot para um artefato anterior compatível com o novo segredo e já testado; não religar código com token revogado. Se não houver artefato de reversão compatível, manter apenas telegramBot parado enquanto corrige ou prepara outra revisão aprovada. Não revogar até aceitar essa contingência.
