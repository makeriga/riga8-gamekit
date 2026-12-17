# Latvian folk melodies (verified transcriptions)

Each `.abc` file holds the melody line only, with verse 1 as `w:` lyrics and the other verses as `%%` comments. Every file was transcribed from a printed score, not from memory, and checked in four ways:

1. A visual read of a 400 dpi render, with staff-position guides drawn on the image.
2. A second, independent read by an automatic filled-notehead detector. It agreed on every filled note; half notes were checked by eye.
3. A script that checks every bar adds up to the time signature and that the lyric syllables match the note count.
4. A sine-wave WAV render to listen to the intervals.

**Source site.** All scores (the three game-11 winter songs added in Nov 2026 too) come from Die Klingende Brücke (klingendebruecke.de), "Liedarchiv", Latvian section. Those PDFs are modern engravings from 2017 to 2020. We copied only the traditional tune (pitches and rhythm). We did not copy any harmony, layout or translation.

| Song | File | Source | Licence reasoning | Confidence | Native listener should check |
|---|---|---|---|---|---|
| Pūt, vējiņi | `put-vejini.abc` | KB no. 85, top voice of the Andrejs Jurjāns setting (1884). [PDF](https://www.klingendebruecke.de/wp-content/uploads/2025/05/0085_Putvejinidze_3_let.pdf), p.1 | Traditional melody. The arranger Jurjāns died in 1922. | **High.** The melody is identical in KB no. 150 (Lohmann setting), and it matches the tune sung at Song Festivals as I remember it. | The 3/4 rhythm in bar 2 and bar 7: a pair of eighth notes sung to one syllable ("ji", "Kur"). |
| Rīga dimd! | `riga-dimd.abc` | KB no. 758, unaccompanied melody. [PDF](https://www.klingendebruecke.de/wp-content/uploads/2020/03/0758_Rigadimdriga_3_let.pdf), p.1 | Traditional melody. The source has no arranger. | **High** for the transcription. **Medium** for whether it is the version people usually sing. | Bars 1–2 are sostenuto with fermatas, and the "Trallalla" half repeats. Choral versions of this song (e.g. festival settings) may differ in rhythm. |
| Bēdu, manu lielu bēdu | `bedu-manu-lielu-bedu.abc` | KB no. 1543, unaccompanied melody. [PDF](https://www.klingendebruecke.de/wp-content/uploads/2023/09/1543_Bedumanuliel_3_let.pdf), p.1 | Traditional melody. The source has no arranger. | **High** for the transcription. **Medium** for whether it is the usual sung version. | Both halves repeat as printed. Check the refrain syllables "ra-di-rī-di-rī-di" in bar 6 and the F major key. |
| Div' dzelteni kumeliņi (slot 4: a lively song) | `div-dzelteni-kumelini.abc` | KB no. 1881, unaccompanied melody. [PDF](https://www.klingendebruecke.de/wp-content/uploads/2018/01/1881_Divdzeltenik_3_let.pdf), p.1 | Traditional melody. The source has no arranger. | **High** for the transcription. **Medium** for whether it is the usual sung version. | The fermata on the tied "No" in bars 8–9, and the 16th-note "Tra-ri-di" figure. |
| Aijā, žūžū, lāča bērni (bonus lullaby) | `aija-zuzu-laca-berni.abc` | KB no. 10, unaccompanied melody. [PDF](https://www.klingendebruecke.de/wp-content/uploads/2021/07/0010_Aijazuzulaca_3_let.pdf), p.1 | Traditional melody. The source has no arranger. | **High.** It matches the familiar tune. | Nothing specific. |
| Tumsa, tumsa, kas par tumsu! (game 11: winter night song, replaces Klusa nakts) | `tumsa-tumsa.abc` | KB no. 1665, unaccompanied melody. [PDF](https://www.klingendebruecke.de/wp-content/uploads/2022/05/1665_Tumsatumsaka_3_let.pdf), p.1 | Traditional melody. The source has no arranger. | **High** for the transcription. **Medium** for whether it is the usual sung version. | The 16th-note pairs sung to one syllable ("sa", "ju") and the C#4 leading note in bars 7 and 11. |
| Pūti, pūti, ziemeļīti (game 11: Christmas Eve song, replaces We Wish You a Merry Christmas) | `puti-puti-ziemeliti.abc` | KB no. 1940, unaccompanied melody. [PDF](https://klingendebruecke.de/wp-content/uploads/2024/12/1940_Putiputiziem_3_let.pdf), p.1 | Traditional melody (a Ziemassvētki song with the "kaladū" refrain). The source has no arranger. | **High** for the transcription. **Medium** for whether it is the usual sung version. | Page 3 of the source prints the tune a tone higher (E minor); page 1 (D minor) is used. |
| Teci, teci, kumeliņi (game 11: replaces Jingle Bells) | `teci-teci-kumelini.abc` | KB no. 105, unaccompanied melody. [PDF](https://www.klingendebruecke.de/wp-content/uploads/2019/02/0105_Tecitecikume_3_let.pdf), p.1 | Traditional melody ("Tautasdziesma"). The source has no arranger. | **High** for the transcription. **Medium** for whether it is the usual sung version. | The "Aijaijā, trallalā" half repeats as printed; the 16th pairs on "vis" and "te". |

**Licence caveat.** Four of the five sources (all except Pūt, vējiņi) are modern melody-only engravings that do not name an arranger or collector. A bare traditional tune is not an arrangement. Still, a cross-check against a pre-1955 print would make the provenance airtight. For example: Jurjāns' *Latvju tautas mūzikas materiāli*, Vītols' *100 Latvian Folk Songs* (1906, on IMSLP), or Melngailis.

**Tempos.** All `Q:` values are our own choice. The sources give only tempo words ("mēreni", "paātri") or nothing.

**Winter songs (Nov 2026).** Checked the same way: a visual read of 300/400 dpi renders, the
filled-notehead detector (agreed on every filled note; the final half note of Tumsa checked by
eye) and the bar/syllable checker. Searched for other Latvian Christmas songs with a free score:
Dārziņš' "Ja uz Betlēmi es ietu" (1909, words Poruks; both public domain) is on IMSLP (#747027)
but its download needs the disclaimer cookie, not permitted in this session; Commons was rate
limited (HTTP 429); CPDL refused (HTTP 403). The Klingende Brücke index (19.05.2025) has one
Latvian Christmas song (Pūti, pūti, ziemeļīti). Tumsa, tumsa and Teci, teci were chosen as the
best winter-night and sleigh-ride fits among its other Latvian songs.

## Not done

- **Kur tu teci, gailīti mans** and **Es dziedāšu par to dziesmu**: no free score was found. They are not in the Klingende Brücke archive.
- **Div' dūjiņas gaisā skrēja**: this is the Dāvids Cimze setting (Cimze died 1881, so it is public domain). The only score found is the Wikimedia Commons image `Div' dūdiņas gaisā skrēja.jpg`, which shows only the opening, and Commons returned HTTP 429 (rate limit) on every attempt.
- **Vītols, 100 Latvian Folk Songs** (IMSLP #111115): downloading needs the IMSLP disclaimer cookie, and that request was not permitted in this session. It is the best next source for slots 4 and 5.
- **Lead for slot 5**: "Lokatiesi, mežu gali" is a Song Festival classic, harmonised by Emilis Melngailis (who died in 1954). It is KB no. 484: https://www.klingendebruecke.de/wp-content/uploads/2020/11/0484_Lokatiesimez_3_let.pdf. It was not transcribed because the two-voice layout with ties and fermatas could not be read with high confidence.
