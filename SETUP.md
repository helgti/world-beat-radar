# Configuração única (≈ 30 minutos)

Depois disto o canal publica sozinho, todas as semanas, sem custos.

## 1. Chave do YouTube (Google Cloud — grátis)

1. Abre https://console.cloud.google.com com a conta Google do canal e cria um projeto (ex.: "World Beat Radar").
2. **APIs e serviços → Biblioteca** → pesquisa **YouTube Data API v3** → **Ativar**.
3. **APIs e serviços → Ecrã de consentimento OAuth** → tipo **Externo** → preenche o nome da app e o teu email → em "Utilizadores de teste" adiciona o teu email.
4. **Importante:** no ecrã de consentimento, carrega em **Publicar aplicação** (estado "Em produção"). Se ficar em "Teste", a autorização caduca ao fim de 7 dias e a automação pára.
5. **Credenciais → Criar credenciais → ID de cliente OAuth** → tipo **Aplicação Web** → em "URIs de redirecionamento autorizados" põe exatamente:
   `https://developers.google.com/oauthplayground`
6. Copia o **ID de cliente** e o **Segredo do cliente**.

## 2. Obter o token de acesso (sem programar)

1. Abre https://developers.google.com/oauthplayground
2. Engrenagem (canto superior direito) → marca **Use your own OAuth credentials** → cola o ID e o segredo.
3. No passo 1, na caixa "Input your own scopes" escreve `https://www.googleapis.com/auth/youtube.upload` → **Authorize APIs** → escolhe a conta do canal → continua (aviso "app não verificada": **Avançadas → Continuar**).
4. No passo 2, carrega **Exchange authorization code for tokens** e copia o **Refresh token**.

## 3. Guardar as 3 chaves no GitHub

No repositório: **Settings → Secrets and variables → Actions → New repository secret**. Cria estes três:

| Nome | Valor |
|---|---|
| `YT_CLIENT_ID` | o ID de cliente |
| `YT_CLIENT_SECRET` | o segredo do cliente |
| `YT_REFRESH_TOKEN` | o refresh token |

## 4. Testar

1. Separador **Actions → "Top 100 Europa semanal" → Run workflow** (deixa "dry_run" ligado). Gera o vídeo sem publicar; descarrega-o em "Artifacts" para veres.
2. Se gostares, corre outra vez com "dry_run" **desligado**: publica de verdade.
3. A partir daí corre sozinho todas as sextas às 09:00 UTC (muda a hora em `.github/workflows/weekly.yml`).

## 5. Vídeos ficam privados? (normal no início)

A Google põe como **privados** os vídeos enviados por projetos de API novos até os auditar. Pede a auditoria (grátis) no formulário "YouTube API Services – Audit and Quota Extension Form". Até lá, abre o vídeo no YouTube Studio e muda para Público (1 toque).

## Ajustes

Tudo o que podes querer mudar está em `wbr/config.py` (países, pesos, duração dos slides).
A música de fundo é original e vive em `assets/music.mp3`; podes trocá-la por outra faixa livre de direitos.
