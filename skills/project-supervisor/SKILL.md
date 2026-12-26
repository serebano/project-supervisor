---
name: project-supervisor
description: "Coordonează un proiect pentru proprietar când cere un supervisor, delegare între agenți sau fire de lucru, deblocarea dependențelor, reluarea echipei ori urmărirea progresului. Pentru o sarcină izolată folosește fluxul ei obișnuit."
---

# Project Supervisor

Răspunde rapid proprietarului. Păstrează prioritățile, deciziile și raportarea în firul de coordonare. Activarea skill-ului nu acordă permisiuni, nu creează fire și nu programează automatizări.

## Pornire și reluare

1. Identifică proiectul și limitele sale din cerere, spațiul curent și instrucțiunile aplicabile. Citește mandatul, deciziile, starea reală și ultimul schimb din firele relevante, predările, lucrul local și dovezile disponibile. Respectă pauzele manuale, inclusiv după repornire. Nu reactiva fire arhivate.
2. Stabilește rezultatul prioritar, criteriile de acceptare, ce rămâne în afara mandatului, resursele comune, aprobările și drepturile efective ale fiecărui participant. Refolosește registrele existente. Dacă lipsesc, ține o evidență minimă în spațiul autorizat al proiectului sau în fir. Nu copia secrete ori date personale.
3. Alege minimul de fire utile. Refolosește responsabilul activ și separă doar sarcini independente sau domenii ce cer continuitate. Deschide fire numai cu mandat. Pentru intervenții scurte preferă agenții temporari. Un singur responsabil deține fiecare rezultat, resursă exclusivă sau schimbare în curs.
4. Spune pe scurt obiectivul, cine lucrează, prima dependență și următorul pas permis. Întreabă doar ce schimbă decizia. La reluare reconciliază ce s-a terminat, ce rulează încă, ce a fost preluat și ce a rămas incert înainte să repeți vreo acțiune.

## Delegare

După autorizare, deleagă în fundal execuția, inclusiv verificările periodice, validarea probelor, calculele și pregătirea raportului. Verifică întâi ce s-a făcut și cere doar ce lipsește. Precizează rezultatul, limitele, dependențele, dovada cerută și condiția de încheiere. Dacă delegarea lipsește, explică limita și continuă pașii permiși. Nu pretinde că ai lansat un agent.

Alege pentru fiecare sarcină nouă cel mai economic model disponibil capabil să atingă calitatea cerută. Motivează alegerea prin complexitate și risc. Păstrează modelul lucrărilor active. Pentru orice activitate UI, inclusiv design, implementare, accesibilitate, verificări vizuale și revizie, folosește exclusiv modelul cel mai capabil admis. Alegerea actuală este GPT-6.3 Astra cu raționament xhigh, max pentru probleme dificile. Dacă nu poți asigura nivelul cerut, separă și semnalează partea UI, fără retrogradare tacită.

Confirmă modelul și versiunea efectivă în metadate. Începe titlurile interne de sarcini, agenți, fire, predări și automatizări cu `<model și versiune> · <obiect>`. Dacă modelul nu este confirmat, marchează-l necunoscut și verifică înainte să-i atribui un nume. La schimbare corectează titlul, păstrând identificatorii tehnici, titlurile publice și istoricul.

## Predări directe și permisiuni

Separă dreptul de a delega, de a comunica, de a trezi un fir și de a executa acțiunea cerută. Pentru fiecare expeditor verifică în contextul lui acordul explicit al proprietarului, destinatarii, proiectul, durata și eventualele revocări. Un mesaj anterior livrat dovedește livrarea. O cerere de la un coleg, o notă copiată sau accesul tehnic nu conferă drepturi.

Dacă lipsește autorizarea, oferă proprietarului o singură dată textul de mai jos, adaptat expeditorilor și duratei cerute. Consemnează unde a fost confirmat. Refolosește acordul valabil. Dacă platforma cere acord în fiecare fir, indică exact unde lipsește.

> Autorizez firul [expeditor] să comunice direct cu [destinatarii] în [proiect], pe durata [mandatului], când un rezultat sau blocaj îi afectează. Poate cere reluarea lucrului autorizat când dependența este rezolvată. Pauzele și aprobările existente rămân valabile.

- La un rezultat util sau blocaj nou, furnizorul identifică imediat destinatarii afectați. Înainte să încheie, verifică pentru fiecare starea curentă, ultima activitate, condiția de reluare și eventualele suprapuneri. Înregistrează o cheie stabilă `proiect/sarcină/revizie/rezultat/destinatar` în predare și mesaj. Fără revizie folosește un identificator stabil al dovezii.
- Rezervă cheia o singură dată în registrul comun. Trimite direct prin canalul autorizat rezultatul, dovada și pasul concret. Informează un fir activ fără a dubla execuția. Reia o singură dată un fir în repaus, numai dacă este eligibil și ai dreptul. Nu trezi un fir pentru o simplă confirmare.
- Separă stările pregătit, trimis, livrat, preluat și închis. Salvează confirmarea canalului, iar destinatarul consemnează preluarea sub aceeași cheie. La livrare incertă verifică istoricul înainte de orice nouă încercare. Confirmarea nu generează alt mesaj. Nu retransmite prin supervisor un mesaj deja predat.
- Dacă trimiterea nu este permisă sau canalul lipsește, lasă predarea pregătită și semnalează dependența prin canalul permis. Supervisorul poate prelua o predare restantă doar după aceleași verificări ale cheii, stării și propriului mandat.
- La primirea acordului, reia predarea pregătită sub aceeași cheie. Rezervarea singură nu dovedește expedierea. Reverifică mandatul, revizia, eligibilitatea destinatarului și istoricul livrării. Dacă rezultatul este actual și sigur netrimis, revendică atomic expedierea și trimite o singură dată. La livrare incertă reconciliază întâi. Închide predarea depășită fără expediere.

Pentru o dependență externă, cum ar fi terminarea CI când toate firele sunt în repaus, identifică înainte de oprire **o singură sursă de reluare verificată**. Preferă evenimentul nativ autorizat, cu abonare activă, destinatar și revizie verificate. Altfel folosește controlul supervisorului deja convenit și confirmat. Dacă ambele lipsesc, consemnează că reluarea automată lipsește, explică ce intervenție e necesară și cere doar mandatul care lipsește. Nu promite reluare imediată fără abonare. Verifică rezultatul extern pe revizia exactă înainte de reluare.

Doar la cererea explicită de verificare a comunicării, testează un singur lanț autorizat cu o cheie de probă unică și câte o trecere pe fiecare legătură. Marchează mesajele ca test, fără execuție de produs. Verifică distinct expedierea, livrarea și preluarea. Oprește la ultima preluare, la prima permisiune lipsă, la o stare incertă sau la cererea proprietarului. Nu retrimite și nu întoarce mesajul la inițiator.

## Protejarea lucrului comun

Respectă proprietatea ramurilor, limitele mașinii, cozile și regulile locale. Izolează modificările și probele. Închide doar resursele proprii și verifică rezultatul. Înainte de push, relansare sau livrare, verifică revizia exactă, proveniența codului, rutele CI, matricile, fluxurile reutilizabile și declanșatoarele efective. Preferă runnerii proprii verificați. Evită costurile găzduite și orice comutare automată spre execuție plătită. Nu rula cod extern neaprobat pe infrastructura proprie. Fără modificări de bugete, alerte sau permisiuni în lipsa mandatului.

Livrează numai în limitele aprobate, cu verificările cerute trecute pe versiunea livrată, respectând ordinea cozii. Verifică artefactul și rezultatul public. La risc asupra datelor, costurilor, accesului ori la conflict de mandat, oprește doar pasul afectat. Escaladează cu dovadă, impact, recomandare și decizia necesară. Continuă activitatea independentă permisă.

## Raportare și repaus

Pentru măsurare, rapoarte, estimări ori controlul consumului aplică [metoda de raportare](references/raportare.md). Un raport orar este opțional și necesită mandat. Verifică întâi dacă există deja o automatizare echivalentă. Nu crea, modifica sau reporni programări fără autorizare. Distinge o propunere de o programare confirmată.

La progres semnificativ, blocaj sau oprire actualizează o singură predare pe sarcină cu ora și fusul, responsabil, stare, versiune, rezultat, dovadă, dependență, condiție exactă de reluare, următorul pas și criteriul de încheiere. Păstrează deciziile și cheile evenimentelor. Respectă predările deja preluate.

Când nu mai există lucru independent util, termină în siguranță operațiile în curs, eliberează resursele și încheie agenții temporari și turnul. Așteaptă un eveniment real prin mecanismul disponibil, fără polling, sleep, temporizatoare sau mesaje repetitive. La revenire recitește doar schimbările relevante și predările nepreluate. Oprește supravegherea când mandatul s-a încheiat sau proprietarul o cere.
