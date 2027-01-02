# CTSA — Convert To Stencil Art

Stuur een foto naar je eigen server, en je krijgt een zwart-wit
stencil terug als PNG-bestand.

```bash
curl -X POST http://jouw-server:8001/stencil \
  -H "X-API-Key: jouw-sleutel" \
  -F "file=@foto.jpg" \
  -o stencil.png
```

## Hoe het werkt

De omzetting gebeurt — net als in het oudere project `vstencil` — in
twee stappen:

1. **OpenAI** (`gpt-image-2.6-flare`, `images.edit`) tekent de foto om
   tot stencil art, met een prompt uit `prompts/`. Let op: het model
   `gpt-image-1-mini` uit het oude `vstencil` is door OpenAI stopgezet
   op 1 december 2026 en werkt niet meer; `gpt-image-2.6-flare` is
   de opvolger (sneller/duurder dan 1-mini — de prijs per afbeelding
   is hoger). De kwaliteit staat op `low` (aanpasbaar met
   `OPENAI_IMAGE_QUALITY` in `.env`): het goedkoopst, ca. $0,03 per
   stencil, en ruim genoeg omdat het resultaat toch naar puur
   zwart/wit gaat.
2. **Lokaal nabewerken** met Pillow: normaliseren naar puur zwart/wit,
   vereenvoudigen (fijne lijntjes en kleine vlekjes weghalen, zodat
   het stencil grof blijft; sterkte met `STENCIL_SIMPLIFY_FACTOR` in
   `.env`, standaard 8, hoger is grover), bijsnijden tot de zwarte
   pixels, en daarna wit volledig doorzichtig maken en zwart op 80%
   dekking zetten — zodat het stencil als laag over iets anders
   gelegd kan worden.

Er zijn twee stijlen (`style`-parameter):

| Stijl | Wat hij doet |
| --- | --- |
| `algemeen` (standaard) | Elke foto omzetten naar stencil art |
| `portret` | Alleen gezicht, hoofd en haar; achtergrond weg, geschikt voor een grote zandtekening |

```bash
curl -X POST http://jouw-server:8001/stencil \
  -H "X-API-Key: jouw-sleutel" \
  -F "file=@portret.jpg" -F "style=portret" \
  -o stencil.png
```

## Installatie op je server

```bash
git clone https://github.com/gvdkooij/ctsa.git
cd ctsa
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Zet in `.env` je OpenAI API-sleutel (`OPENAI_API_KEY`, van
platform.openai.com, pay-per-use) en optioneel een `CTSA_API_KEY`
voor aanroepers. Zonder OpenAI-sleutel geeft de API een duidelijke
foutmelding in plaats van een stencil.

## Starten

```bash
chmod +x run.sh
./run.sh
# of als systemd-service: kopieer ctsa.service naar /etc/systemd/system/
```

De API luistert dan op poort 8001. Test met `GET /health` — die zegt
ook of er een OpenAI-sleutel is ingesteld.

## Gebruik

Alleen JPG, PNG en WebP, max 20 MB (aanpasbaar met `CTSA_MAX_BYTES`
in `.env`). Het antwoord is direct het stencil als PNG-bestand; het
origineel en het resultaat worden ook bewaard in `outputs/`.

Met een API-sleutel (aanrader zodra de server van buiten bereikbaar
is): zet `CTSA_API_KEY` in `.env` en stuur hem mee als `X-API-Key`
header. Zonder sleutel in `.env` is er geen sleutelcontrole.

## Veiligheid

`ctsa` is een **openbare** repository. Zet dus nooit sleutels in Git:

- `.env` en `outputs/` staan in `.gitignore`.
- Je OpenAI-sleutel staat nergens in deze code — alleen in `.env`
  op je eigen server.
- Deel de `X-API-Key` met niemand die geen stencil mag laten maken
  (elke aanroep kost OpenAI-tegoed).

## Bestanden

| Bestand | Wat het is |
| --- | --- |
| `app.py` | FastAPI-server: `POST /stencil`, `GET /health` |
| `stencil.py` | Omzetting via OpenAI + normaliseren + vereenvoudigen + bijsnijden + wit doorzichtig / zwart 80% |
| `prompts/super_simple.txt` | Prompt voor stijl `algemeen` |
| `prompts/stencil.txt` | Prompt voor stijl `portret` |
| `run.sh` | Start de API op poort 8001 |
| `ctsa.service` | Voorbeeld systemd-service |
| `.env.example` | Voorbeeldinstellingen (kopieer naar `.env`) |
