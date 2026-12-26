# Project Supervisor

Skill în limba română pentru Codex. Ajută un coordonator să împartă lucrul între agenți, să urmărească dependențele și să explice ce s-a verificat pe fiecare versiune.

```text
$project-supervisor Coordonează proiectul curent. Începe cu obiectivul,
responsabilii și primul blocaj. Folosește dovezile deja disponibile.
```

Skill-ul se adaptează echipei și instrumentelor disponibile. Delegarea și mesajele între fire cer autorizare. Instalarea nu pornește agenți, nu modifică permisiuni și nu programează automatizări.

## Instalare

Cu Git și Python 3.9 sau mai nou, rulează într-un director în care nu există deja un checkout cu acest nume.

```sh
git clone --branch v1.0.0 https://github.com/serebano/project-supervisor.git
cd project-supervisor
python3 install.py
```

Pe Windows poți folosi `py -3` în loc de `python3`. Scriptul copiază numai cele trei fișiere ale skill-ului în `~/.agents/skills/project-supervisor`. Se oprește dacă găsește deja instalarea aici sau în directorul de skill-uri din `CODEX_HOME`. Nu descarcă nimic și nu editează instrucțiunile globale.

Alternativ, descarcă [arhiva v1.0.0](https://github.com/serebano/project-supervisor/releases/download/v1.0.0/project-supervisor.zip). Compară SHA-256 cu [suma publicată](https://github.com/serebano/project-supervisor/releases/download/v1.0.0/SHA256SUMS). Extrage arhiva într-un director temporar și mută folderul `project-supervisor` în `~/.agents/skills/` numai dacă destinația este liberă.

Într-o sesiune nouă, invocă exemplul de mai sus. Dacă skill-ul nu apare, repornește Codex și verifică [modul de descoperire a skill-urilor](https://developers.openai.com/codex/skills/).

## Pornire opțională la proiecte noi

Codex poate alege skill-ul după descriere. Pentru a cere explicit coordonarea la pornirea unui proiect, adaugă manual următorul paragraf în fișierul global de instrucțiuni pe care îl folosești deja.

```text
La începutul unui proiect pe care îți cer să îl coordonezi, folosește
$project-supervisor. Verifică mai întâi mandatul și rolurile existente.
Cere acordul lipsă înainte de delegare sau comunicare între fire.
```

Fișierul global este de regulă `~/.codex/AGENTS.md`. Dacă ai definit `CODEX_HOME`, caută acolo. Un `AGENTS.override.md` global cu conținut are prioritate. Păstrează instrucțiunile existente și deschide o sesiune nouă. Pentru a renunța la această preferință, elimină doar paragraful adăugat. Vezi [ierarhia instrucțiunilor Codex](https://developers.openai.com/codex/guides/agents-md/).

## Lucrul cu echipa

- Precizează obiectivul prioritar, limitele de lucru și acțiunile permise. Verifică disponibilitatea modelelor indicate în [instrucțiunile skill-ului](skills/project-supervisor/SKILL.md).
- Când o dependență externă se încheie, reluarea automată necesită un eveniment configurat sau o verificare periodică autorizată. Fără acestea, revino în fir și cere reluarea după verificarea rezultatului.
- Pentru un raport, cere separat progresul tehnic, probele funcționale și primul blocaj. [Metoda de raportare](skills/project-supervisor/references/raportare.md) explică estimările și rezerva de resurse.

## Actualizare

Într-un checkout curat, alege versiunea dorită din [Releases](https://github.com/serebano/project-supervisor/releases). Înlocuiește `v1.0.0` cu tagul ales. Verifică modificările locale înainte de schimbarea versiunii.

```sh
git status --short
git fetch origin --tags
git switch --detach v1.0.0
python3 install.py --update
```

Actualizarea păstrează copia anterioară în `project-supervisor-backups`, lângă directorul `skills`, și afișează calea. Dacă fișierele sunt identice, nu le modifică. Pentru revenire, selectează tagul anterior și repetă actualizarea. Modificările personale se pot recupera din copia de siguranță.

[Istoricul versiunilor](CHANGELOG.md)

Poți verifica instalatorul în directoare temporare cu `python3 test_install.py`.
