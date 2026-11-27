# Vacaturezoeker

Elke ochtend haalt dit script nieuwe vacatures op, gooit alles weg wat niet past, controleert of de link nog werkt en zet het resultaat op een eigen webpagina. Het draait gratis op GitHub en gebruikt Claude niet.

## Eenmalig instellen (ongeveer 10 minuten)

1. **Adzuna-sleutel.** Maak een gratis account op https://developer.adzuna.com en kopieer je `app_id` en `app_key`.
2. **GitHub-repository.** Maak op https://github.com een nieuwe repository, bijvoorbeeld `vacaturezoeker`, en zet hem op **Public**. Er staat niets persoonlijks in. Upload alle bestanden uit deze map, inclusief de verborgen map `.github`.
3. **Sleutels opslaan.** Ga naar Settings, Secrets and variables, Actions, en maak twee secrets: `ADZUNA_APP_ID` en `ADZUNA_APP_KEY`.
4. **Eerste run.** Ga naar het tabblad Actions, kies "Dagelijkse vacaturezoeker" en klik op "Run workflow".
5. **Pagina aanzetten.** Ga naar Settings, Pages, kies Branch `main` en map `/docs`. Na een minuut staat je bord op `https://<jouwnaam>.github.io/vacaturezoeker/`. Zet die link in je telefoon op het beginscherm.

Daarna draait het elke ochtend vanzelf.

## Bijsturen

Alles zit in `config.json`. Je kunt dat bestand op GitHub direct aanpassen met het potloodje.

- `zoektermen`: wat er wordt opgezocht.
- `titel_moet_bevatten` en `titel_uitsluiten`: de vacaturetitel moet een van de eerste bevatten en mag geen van de tweede bevatten. Salesforce, stages, senior en lead staan nu in de uitsluitlijst.
- `bedrijven_uitsluiten`: uitzendbureaus en andere bedrijven die je niet wilt zien.
- `omschrijving_uitsluiten`: bijvoorbeeld een verplichte tweede taal.
- `stijl_plus` en `stijl_min`: woorden in de vacaturetekst die de vacature hoger of lager zetten, voor de moderne en informele sfeer die je zoekt.
- `bedrijfsfeeds`: bedrijven die je zelf volgt. Dit werkt voor bedrijven die Greenhouse of Recruitee gebruiken. De naam in de adresbalk van hun vacaturepagina (`naam.recruitee.com` of `job-boards.greenhouse.io/naam`) is de `token`.

## Wat het script niet kan

- **Afstand tot het station.** Elke kaart heeft een kaartlink. Bij Ede en Utrecht moet je zelf even kijken of het kantoor niet op een afgelegen terrein zit. Daarom staat Amsterdam ook breed. Wil je alleen bij de Amstel, schrap dan de vacatures zonder Amstel in de adresgegevens met de hand.
- **LinkedIn en Indeed.** Die bieden geen vrije koppeling. Adzuna bundelt veel van dezelfde vacatures. Voor LinkedIn zet je in de app een zoekopdracht met melding aan.
- **Linkcontrole.** Een link telt als dood bij een 404 of 410, of als de pagina zegt dat de vacature gesloten is. Sites die bots blokkeren worden niet weggegooid maar krijgen geen label "Link gecontroleerd".

## Lokaal proberen

```
python zoeker.py --demo     # voorbeeldgegevens, geen internet nodig
python zoeker.py            # echt, met ADZUNA_APP_ID en ADZUNA_APP_KEY als omgevingsvariabelen
```
