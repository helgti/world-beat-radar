# Configuração única (≈ 30 minutos)

Depois disto, o canal cria sozinho uma playlist nova todas as sextas-feiras com o Top 100 Europa, sem custos.
(Cada playlist usa os vídeos oficiais que já existem no YouTube; não carregamos música nenhuma.)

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
3. No passo 1, na caixa "Input your own scopes" escreve **`https://www.googleapis.com/auth/youtube`** → **Authorize APIs** → escolhe a conta do canal → continua (aviso "app não verificada": **Avançadas → Continuar**) → aceita as permissões.
4. No passo 2, carrega **Exchange authorization code for tokens** e copia o **Refresh token**.

## 3. Guardar as 3 chaves no GitHub

No repositório: **Settings → Secrets and variables → Actions → New repository secret**. Cria estes três:

| Nome | Valor |
|---|---|
| `YT_CLIENT_ID` | o ID de cliente |
| `YT_CLIENT_SECRET` | o segredo do cliente |
| `YT_REFRESH_TOKEN` | o refresh token |

## 4. Testar (por esta ordem)

No separador **Actions → "Top 100 Europa semanal" → Run workflow**:

1. **modo = ver-ranking**: só mostra o ranking (não precisa de chaves).
2. **modo = ensaio**: procura o vídeo de cada música no YouTube, mas não cria a playlist. Podes ver o resultado nos registos.
3. **modo = publicar**: cria a playlist a sério (ficou pública).

A partir daí corre sozinho todas as sextas às 09:00 UTC (muda a hora em `.github/workflows/weekly.yml`).

## Limites da Google (grátis)

A Google dá 100 pesquisas por dia e 10 000 pontos por dia ao projeto. Criar uma playlist de 100 músicas gasta cerca de 5 000 pontos
e só pesquisa os vídeos das músicas novas (os já encontrados ficam guardados em `data/video_ids.json`).
Na primeira vez são ~95 pesquisas; depois só as músicas novas da semana. **Não corras "ensaio" e "publicar" no mesmo dia na primeira semana.**

## Ajustes

Tudo o que podes querer mudar está em `wbr/config.py` (países, pesos, se a playlist é pública ou não listada).
O gerador de vídeo de ranking (`python run.py --video`) ficou como extra opcional; não é usado no agendamento.
