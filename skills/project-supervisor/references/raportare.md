# Progres, consum și raportare

## Fixează baza proiectului

Alege criterii distincte, verificabile, conforme obiectivului. Stabilește o singură dată numitorii, ponderile, ordinea și definiția probelor. Respectă grila proprietarului. În lipsa ei folosește ponderi egale și anunță convenția. Păstrează separat opționalele și numără o contribuție comună o singură dată. Urmărește separat versiunea publică și fiecare candidat identificabil.

| Scor tehnic pe criteriu | Dovadă minimă |
|---|---|
| 0 | Absență confirmată |
| 0,25 | Design tehnic concret sau implementare începută |
| 0,5 | Componentă reutilizabilă, izolată ori parțială |
| 0,75 | Integrare specifică proiectului cu lipsuri explicite |
| 1 | Implementare completă pentru criteriul stabilit |
| ? | Date insuficiente |

Progresul tehnic este `100 × suma(pondere × scor) / suma ponderilor`. Pentru necunoscute, raportează o limită inferioară cu ponderea cunoscută sau un interval, păstrând întregul numitor. Dacă numitorul lipsește, marchează necunoscut. Documentează pentru fiecare scor responsabilul, data, versiunea, sursa și limita. Un patch predat rămâne separat până la integrarea verificată.

Verificarea funcțională este `100 × probe complete trecute / total probe cerute`. Verifică separat canalele de utilizare cerute. Delimitează probele reale de simulări, teste izolate, probe generice sau istorice. Numără distinct reușite, eșecuri, parțiale, blocate și neverificate. Nu combina revizii. Păstrează istoricul și revalidează pe criteriu dacă se schimbă codul, dependențele, mediul ori permisiunile. Cere retestare țintită la impact sau incertitudine. Pentru fluxul complet cere dovada pe aceeași instanță și același artefact, cu identitate verificată între etape. Testează autorizarea, persistența și recuperarea atunci când fac parte din rezultat.

## Comunică doar ce este justificat

În ritmul convenit, inclusiv orar dacă este cerut, rezumă publicul și candidatul, procentele cu numitori, proba completă, schimbarea de la trimiterea anterioară, munca parțială, primul blocaj, responsabilul, pasul următor și resursele rămase. Fără noutăți, evită mesaje repetitive în afara rapoartelor cerute.

Păstrează distinct ultima observație și ultimul raport transmis. Înregistrează ora, metoda, versiunile, numitorii, valorile brute, consumul și dovezile. Calculează diferențele în puncte procentuale din valori nerotunjite. La schimbări de metodă, numitor, obiect sau fereastră de consum, semnalează schimbarea și marchează diferența necomparabilă dacă nu poți reconstrui aceeași bază. La prima observație nu inventa o variație.

Rezervă un identificator unic pentru fiecare raport. După livrare confirmată actualizează atomic istoricul și baza transmisă, într-o tranzacție sau într-un singur fișier temporar în același director, înlocuit prin redenumire sub blocare. Verifică revizia înaintea scrierii concurente. Nu avansa baza la verificări intermediare. Dacă procesul s-a întrerupt, caută identificatorul în istoricul livrărilor și reconciliază înainte de retransmitere.

## Protejează rezerva

Citește consumul real disponibil. Pentru Codex caută fereastra de 10.080 minute în oricare poziție și calculează `100 − usedPercent`. Dacă lipsește, scrie „necunoscut”. Compară consumul și progresul pe ferestre echivalente, cu resetarea precizată. Țintește o rezervă săptămânală de 30%. Dacă ritmul proiectat o amenință, reutilizează dovezile, elimină dublurile, redu activitățile auxiliare și ajustează frecvența controalelor în limitele mandatului. Rezerva este o țintă. Păstrează prioritatea principală în curs, siguranța și calitatea UI. Respectă limitele reale și pauzele.

Estimează finalizarea numai din intervale comparabile, progres efectiv demonstrat și dependențe cu durată cunoscută. Precizează perioada măsurată, ipotezele și intervalul estimat. La ritm instabil, lipsă de date sau blocaj fără termen, declară că termenul este necunoscut și indică proba care ar permite recalcularea.
