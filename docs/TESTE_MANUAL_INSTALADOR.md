# Roteiro de teste manual - instalador Windows do Orbita

Instalador: `build\Output\Orbita-Setup-0.2.0-rc2.exe` (ver tamanho no fim da geracao; por usuario, sem UAC).
Gerar de novo: `powershell -ExecutionPolicy Bypass -File build\build_win.ps1`.

Dica: para nao misturar com seus dados reais, rode antes de abrir o app:
`$env:CLAUDE_WEB_DATA_DIR="$env:TEMP\orbita-teste"` (opcional; sem isso os dados
vao para `%APPDATA%\Orbita`).

## 1. Instalar (sem UAC)
1. De duplo clique no instalador. **Nao pode aparecer a janela de UAC.**
2. Escolha o idioma, avance. Marque "Criar atalho na area de trabalho" se quiser.
3. Confira: `%LOCALAPPDATA%\Programs\Orbita\Orbita.exe` existe.
4. Menu Iniciar -> "Orbita" existe. Configuracoes -> Aplicativos instalados lista "Orbita".
   (Se existir um "Orbita" antigo em `C:\Program Files\Orbita` de testes anteriores,
   desinstale-o: ele e de outra instalacao, em modo administrador.)

## 2. Primeiro uso e bandeja
1. Marque "Executar Orbita" no fim do instalador (ou abra pelo Menu Iniciar).
2. **Nenhuma janela de console deve aparecer.** Um icone do Orbita surge na bandeja
   (pode estar escondido na seta "^" perto do relogio).
3. Menu do icone (botao direito): **Abrir Orbita**, **Abrir no navegador**,
   **Copiar endereco**, **Sair**.
   - Duplo clique / "Abrir Orbita" mostra a janela do app (secao 8); "Abrir no navegador"
     abre a aba normal em `http://127.0.0.1:<porta>/`.
   - "Copiar endereco" -> cole num bloco de notas e confira a URL.

## 3. Criar administrador (so neste PC)
1. Na primeira abertura aparece **"Criar administrador"** (nenhum usuario existe).
2. Crie com e-mail e senha (>= 8 caracteres). Voce entra logado.
3. Reabra a pagina em janela anonima: pede login normalmente (nao oferece criar admin).

## 4. Recusa fora do PC (importante)
Antes de criar o admin (use um banco novo, ver dica acima), a partir de **outro
dispositivo** (celular no Wi-Fi de casa ou via Tailscale), abra
`http://<IP-do-PC>:<porta>/`:
- A tela mostra o aviso "so pode ser criado no proprio computador" e **sem formulario**.
- No proprio PC, abrir pelo IP da rede de casa ou do Tailscale tambem e recusado
  (so `127.0.0.1` / `::1` valem). Depois crie o admin em `http://127.0.0.1:<porta>/`.

## 5. Dados e persistencia
1. Em `%APPDATA%\Orbita` existem `orbita.db` (SQLite), `orbita.log`, `claude_web.log`.
   **Nada de log/dados dentro de `%LOCALAPPDATA%\Programs\Orbita`.**
2. Menu da bandeja -> Sair. O processo `Orbita.exe` some do Gerenciador de Tarefas.
3. Abra de novo: o login continua funcionando e o admin continua existindo.

## 6. Rede/porta
- Se a porta padrao estiver ocupada (outro Orbita/dev rodando), o comportamento nao foi
  testado; use `Orbita.exe --port 18765` para escolher outra.
- Primeira execucao: o firewall do Windows pode perguntar sobre rede privada
  (acesso do celular). Permitir e opcional; sem isso so o PC acessa.

## 7. Desinstalar
1. Configuracoes -> Aplicativos -> Orbita -> Desinstalar (sem UAC).
2. `%LOCALAPPDATA%\Programs\Orbita` some por inteiro.
3. `%APPDATA%\Orbita` **permanece** (seus dados) - apague manualmente se quiser zerar.

## 8. Janela propria (rc2)
1. Ao abrir o app: uma janela "Orbita" (sem barra de endereco) com o icone do Orbita na
   barra de tarefas, ja logada (ou na tela de criar administrador na primeira vez).
2. Redimensione/mova a janela, **Sair** pela bandeja, abra de novo: tamanho e posicao voltam.
3. Feche a janela no X: na **primeira vez** aparece um aviso curto ("continua na bandeja").
   O icone da bandeja continua; `http://<ip-do-pc>:<porta>` no celular continua abrindo.
4. Bandeja -> **Abrir Orbita**: a janela volta (nas proximas vezes sem aviso).
5. Com a janela aberta, abra o Orbita de novo (Menu Iniciar/atalho): **nao** abre segunda
   janela nem segundo servidor; a existente vem para frente.
6. Link externo (https://...) clicado no chat abre no **navegador padrao**, nao no app.
7. Baixar um arquivo / exportar sessao: aparece "Salvar como".
8. Anexar arquivo e colar imagem (Ctrl+V) no campo de mensagem funcionam.
9. Microfone (botao de voz): o Windows/WebView2 pergunta a permissao. Se negar ou nao houver
   microfone, o app avisa e oferece "Abrir o Orbita no navegador".
10. Atalhos: Ctrl+C/V, Ctrl+Shift+T (reabrir aba fechada). F12/DevTools **so** com
    `ORBITA_DEBUG=1` no ambiente. Clique direito nao abre menu do navegador (so em debug).
11. Reserva: com `ORBITA_WINDOW=0` no ambiente o app sobe sem janela (so bandeja + navegador
    padrao). O modo usado em cada abertura fica em `claude_web.log` (`janela: modo
    window|app-browser|browser`); sem WebView2 ele cai sozinho para Edge/Chrome em modo app.
12. **Sair** pela bandeja encerra tudo (janela, bandeja e servidor: a porta fecha).

## Ja verificado automaticamente (nesta maquina)
- Instalacao silenciosa em modo usuario (`Administrative install mode: No`, chave em HKCU).
- App sobe, `/api/setup/status` local; POST `/api/setup/admin` e `/api/auth/register`
  pelos IPs reais da LAN (192.168.1.3), Tailscale (100.118.191.64) e outro adaptador
  -> **403**, 0 usuarios criados; pelo 127.0.0.1 -> 200.
- Desinstalacao remove a pasta inteira.

## NAO verificado (precisa de olho humano)
- Aparencia/funcionamento real do icone na bandeja e do menu (secao 2).
- Fluxo visual da tela de criar administrador no navegador.
- Todo o lado Mac (`build_mac.sh`, jobs do GitHub Actions): nao ha Mac aqui.
