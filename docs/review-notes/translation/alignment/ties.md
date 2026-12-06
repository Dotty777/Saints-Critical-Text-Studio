# Adjacent verses with tied alignment scores

Reading the adopted source and its English at all 549 tied references confirms the existing verse order in each case. Every row has an identifiable name, action, detail or grammatical construction that distinguishes its English from the tied neighbor or neighbors. No tied pair remained indistinguishable on direct reading. This answers the placement question only.

| Edition | Tied references | Tied neighbor comparisons | Zero with empty vocabulary on one side | Other zero scores | Positive tied scores |
| --- | ---: | ---: | ---: | ---: | ---: |
| Greek | 184 | 318 | 91 | 22 | 71 |
| Hebrew and Aramaic | 276 | 505 | 112 | 111 | 53 |
| Latin | 89 | 167 | 71 | 4 | 14 |
| **Total** | **549** | **990** | **274** | **137** | **138** |

Of the 549 references, 441 tied with both adjacent English verses. I checked all 990 directed comparisons, covering 839 distinct within-edition pairs. For example, Greek Nehemiah 11:27 consists solely of the Beersheba entry. Its next recorded verse, 11:30, places an encampment there after identifying Lachish and its fields. In Hebrew Psalms 118:8–9, parallel syntax still distinguishes human beings from nobles. In Latin Exodus 27:15, the description of the *other* side distinguishes a repeated measurement from the first side in 27:14.

## Wording follow-up in Exodus

The Hebrew of 25:5 and 35:7 is identical, including the pointing. The instructions and collection of supplies name the same hides, תְּחָשִׁים. The running English calls them dugong skins in 25:5 and fine leather in 35:7. The same difference appears between the prescribed tent cover in 26:14 and the cover as built in 36:19. The existing translator notes explicitly acknowledge both possible identifications. Choose one running gloss for 25:5, 26:14, 35:7, 35:23, 36:19 and 39:34. Subsequent edition commit `4f55c71d` adopted “fine leather” in all six passages, the term also used in the seven Numbers 4 occurrences and for the sandals in Ezekiel 16:10. The first-occurrence note records the uncertainty. All six passages retain their native references. [Lexical study by Benjamin Noonan](https://doi.org/10.2143/BIB.93.4.3188777)

## Reading the table

References follow each edition at `486dbb8d`. Neighbor numbers are native verse IDs in the same chapter, including gaps where the adopted edition skips a number. Each cue identifies a feature in both the source and the English of the assigned row. In travel lists the arrow runs from departure to arrival. All rows have the same disposition, **order confirmed**.

The score column records why the lexical result was inconclusive. **Empty** means the assigned source or English had no retained model features. **Zero** means both had retained features but the model found no scoring association for either the assigned English or its best neighbor. **Positive** means the assigned English and its best neighbor tied above zero. Across these classes, the table records the result of reading the texts separately from the numerical result.

To reproduce the selection, import [check.py](check.py) and use its `chapter_rows`, `fit` and `score` functions, keeping each book out of training as in `diagnostic`. For each row, compare its assigned score with the maximum score for other immediately adjacent rows in the same book and chapter. Keep the row when their absolute difference is at most `1e-9` and retain **every** neighbor within that tolerance of the assigned score. Read the independent native-language chapter record and the English chapter record at all resulting references.

| Edition | Native reference | Tied neighbor(s) | Score | Distinguishing cue at the assigned reference |
| --- | --- | --- | --- | --- |
| Greek | genesis 10:27 | 26, 28 | Empty | Hadoram, Uzal |
| Greek | genesis 10:28 | 27, 29 | Empty | Abimael, Sheba |
| Greek | genesis 15:19 | 18, 20 | Empty | Kenites, Kenizzites |
| Greek | genesis 25:14 | 13, 15 | Empty | Mishma, Iduma |
| Greek | genesis 25:15 | 14, 16 | Empty | Choddan, Tema |
| Greek | genesis 36:26 | 27 | Positive | Dishon, Hamada |
| Greek | genesis 36:27 | 26 | Positive | Saar, Bilhan |
| Greek | genesis 36:41 | 40, 42 | Zero | Oholibamah, Elah |
| Greek | joshua 12:13 | 14 | Positive | Debir, Asei |
| Greek | joshua 12:14 | 13 | Positive | Hermath, Airath |
| Greek | joshua 12:18 | 19 | Positive | Ophek, Arok |
| Greek | joshua 12:19 | 18, 20 | Positive | Hasom |
| Greek | joshua 12:20 | 19 | Positive | Symoon, Mamroth |
| Greek | joshua 12:23 | 22 | Positive | Eldom, Phenneddor |
| Greek | joshua 13:18 | 17, 19 | Empty | Basan, Bakedmoth |
| Greek | joshua 13:20 | 19, 21 | Empty | Beth-peor, Ashdoth-pisgah |
| Greek | joshua 15:22 | 21, 23 | Empty | Ikam, Regma |
| Greek | joshua 15:26 | 25, 27 | Empty | Sen, Salmaa |
| Greek | joshua 15:27 | 26, 28 | Empty | Serei, Beth-pelet |
| Greek | joshua 15:29 | 28, 30 | Empty | Balah, Bakok |
| Greek | joshua 15:34 | 33, 35 | Empty | Ramen, Tano |
| Greek | joshua 15:38 | 37, 39 | Empty | Dalal, Mizpah |
| Greek | joshua 15:39 | 38, 40 | Empty | Basedoth, Ideadalea |
| Greek | joshua 15:40 | 39, 41 | Empty | Chabra, Maachos |
| Greek | joshua 15:42 | 41, 43 | Empty | Lemna, Ithak |
| Greek | joshua 15:43 | 42, 44 | Empty | Jana, Nezib |
| Greek | joshua 15:50 | 49, 51 | Empty | Anon, Eskaiman |
| Greek | joshua 15:52 | 51, 53 | Empty | Airem, Remna |
| Greek | joshua 15:53 | 52, 54 | Empty | Jemain, Baithachu |
| Greek | joshua 15:56 | 55, 57 | Empty | Jariel, Jarikam |
| Greek | joshua 15:58 | 57, 59 | Empty | Halua, Beth-zur |
| Greek | joshua 15:61 | 60, 62 | Empty | Baddargis, Tharabaam |
| Greek | joshua 18:22 | 21, 23 | Empty | Bethabara, Sara |
| Greek | joshua 18:23 | 22, 24 | Empty | Ain, Phara |
| Greek | joshua 18:26 | 25, 27 | Empty | Massema, Miron |
| Greek | joshua 18:27 | 26, 28 | Empty | Phira, Kaphan |
| Greek | joshua 19:3 | 2, 4 | Empty | Harsola, Bola |
| Greek | joshua 19:4 | 3, 5 | Empty | Elthoula, Boula |
| Greek | joshua 19:5 | 4, 6 | Empty | Ziklag, Beth-machereb |
| Greek | joshua 19:19 | 18, 20 | Empty | Hagin, Siona |
| Greek | joshua 19:20 | 19, 21 | Empty | Dabiron, Kison |
| Greek | joshua 19:21 | 20, 22 | Empty | Remmas, Ieon |
| Greek | joshua 19:38 | 37, 39 | Zero | Keroe, Megala |
| Greek | joshua 19:44 | 43, 45 | Empty | Alkatha, Begethon |
| Greek | joshua 19:45 | 44, 46 | Empty | Hazor, Banaibakat |
| Greek | joshua 21:14 | 15 | Positive | Ailom, Tema |
| Greek | joshua 21:15 | 14 | Positive | Gella, Debir |
| Greek | nehemiah 7:47 | 48 | Positive | Kira, Asuia |
| Greek | nehemiah 7:48 | 47 | Positive | Lebana, Hagaba |
| Greek | nehemiah 7:50 | 49, 51 | Positive | Reaiah, Rezin |
| Greek | nehemiah 7:52 | 53 | Positive | Besai, Mesinom |
| Greek | nehemiah 7:53 | 52, 54 | Positive | Bakbu, Hakupha |
| Greek | nehemiah 7:54 | 53, 55 | Positive | Basaoth, Mehida |
| Greek | nehemiah 7:55 | 54 | Positive | Barkue, Sedirath |
| Greek | nehemiah 10:5 | 4, 6 | Empty | Hattush, Shebani |
| Greek | nehemiah 10:6 | 5, 7 | Empty | Harim, Meremoth |
| Greek | nehemiah 10:13 | 12, 14 | Empty | Hashabiah, Zaccur |
| Greek | nehemiah 10:17 | 16, 18 | Empty | Adonijah, Bigvai |
| Greek | nehemiah 10:18 | 17, 19 | Empty | Ater, Hezekiah |
| Greek | nehemiah 10:19 | 18, 20 | Empty | Hodijah, Hashum |
| Greek | nehemiah 10:21 | 20, 22 | Empty | Magpiash, Meshullam |
| Greek | nehemiah 10:22 | 21, 23 | Empty | Meshezabel, Zadok |
| Greek | nehemiah 10:25 | 24, 26 | Empty | Hallohesh, Phadaeis |
| Greek | nehemiah 10:26 | 25, 27 | Empty | Rehum, Hashabnah |
| Greek | nehemiah 10:27 | 26, 28 | Zero | Ara, Hanan |
| Greek | nehemiah 11:26 | 25, 27 | Zero | Jeshua |
| Greek | nehemiah 11:27 | 26, 30 | Empty | Beersheba alone. v. 30 adds Lachish, fields and an encampment. |
| Greek | nehemiah 12:2 | 1, 3 | Empty | Malluch |
| Greek | nehemiah 12:3 | 2, 7 | Empty | Shecaniah |
| Greek | nehemiah 12:10 | 11 | Positive | Jeshua, Joiakim |
| Greek | nehemiah 12:15 | 14, 16 | Zero | Mannas, Helkai |
| Greek | nehemiah 12:19 | 18, 20 | Zero | Joiarib, Mattenai |
| Greek | nehemiah 12:20 | 19, 21 | Empty | Sallai, Kallai |
| Greek | wisdom-of-solomon 4:13 | 12, 14 | Empty | a short life fulfilling many years |
| Greek | wisdom-of-solomon 7:4 | 3, 5 | Empty | swaddling cloths |
| Greek | luke 3:26 | 25, 27 | Zero | Maath, Semein |
| Greek | luke 3:35 | 34, 36 | Zero | Serug, Reu |
| Greek | 2-corinthians 6:5 | 4, 6 | Empty | imprisonment and sleeplessness |
| Greek | esther 9:8 | 7, 9 | Empty | Pharadatha, Barsa |
| Greek | esther 9:9 | 8, 10 | Empty | Marmasima, Ruphaeus |
| Greek | proverbs 17:19 | 18, 20 | Empty | delight in quarrels |
| Greek | proverbs 27:5 | 4, 6 | Empty | open reproof and concealed friendship |
| Greek | sirach 39:3 | 2, 4 | Empty | proverbs and the riddles in parables |
| Greek | sirach 42:4 | 3, 5 | Zero | accuracy of weights and scales |
| Greek | leviticus 11:15 | 16 | Positive | ostrich and gull |
| Greek | leviticus 11:16 | 15 | Positive | hawk |
| Greek | leviticus 11:17 | 16, 18 | Empty | night raven and ibis |
| Greek | leviticus 11:18 | 17, 19 | Empty | pelican and swan |
| Greek | leviticus 11:30 | 29, 31 | Empty | chameleon and gecko |
| Greek | 1-chronicles 2:37 | 36 | Positive | Aphamel, Obed |
| Greek | 1-chronicles 3:6 | 5, 7 | Empty | Baar, Elisha |
| Greek | 1-chronicles 3:7 | 6, 8 | Empty | Nogah, Naphath |
| Greek | 1-chronicles 3:18 | 17, 19 | Empty | Malchiram, Phaldaias |
| Greek | 1-chronicles 4:25 | 26 | Positive | Salem, Mabasam |
| Greek | 1-chronicles 4:29 | 28, 30 | Empty | Abella, Boosal |
| Greek | 1-chronicles 4:30 | 29, 31 | Empty | Bathun, Herma |
| Greek | 1-chronicles 5:31 | 32 | Positive | Abishua, Boe |
| Greek | 1-chronicles 5:32 | 31 | Positive | Zerahiah, Mariel |
| Greek | 1-chronicles 6:19 | 20 | Positive | Eaal, Eliel |
| Greek | 1-chronicles 6:20 | 19 | Positive | Zuph, Meth |
| Greek | 1-chronicles 6:26 | 27 | Positive | Ethni, Zerah |
| Greek | 1-chronicles 6:30 | 31 | Positive | Asebi, Amaziah |
| Greek | 1-chronicles 6:36 | 37 | Positive | Bokai, Uzzi |
| Greek | 1-chronicles 7:27 | 26 | Positive | Nun, Joshua |
| Greek | 1-chronicles 7:37 | 36, 38 | Empty | Basan, Oa |
| Greek | 1-chronicles 8:4 | 3, 5 | Empty | Abisamas, Nooma |
| Greek | 1-chronicles 8:5 | 4, 6 | Empty | Gera, Sopharphak |
| Greek | 1-chronicles 8:15 | 14, 16 | Empty | Azababia, Orer |
| Greek | 1-chronicles 8:17 | 16, 18 | Empty | Zebadiah, Meshullam |
| Greek | 1-chronicles 8:19 | 18, 20 | Empty | Jakim, Zichri |
| Greek | 1-chronicles 8:20 | 19, 21 | Empty | Elioliaa, Salthi |
| Greek | 1-chronicles 8:22 | 21, 23 | Empty | Ishpan, Obde |
| Greek | 1-chronicles 11:27 | 26, 28 | Empty | Samaoth, Hadite |
| Greek | 1-chronicles 11:33 | 32, 34 | Empty | Azbon, Beerminite |
| Greek | 1-chronicles 11:40 | 39, 41 | Zero | Ira, Etherite |
| Greek | 1-chronicles 11:46 | 45 | Positive | Leiel, Mieite |
| Greek | 1-chronicles 11:47 | 46 | Empty | Daleiel, Jobeth |
| Greek | 1-chronicles 12:6 | 5, 7 | Empty | Azai, Arimuth |
| Greek | 1-chronicles 12:14 | 13, 15 | Zero | tenth Jeremiah, eleventh Melchabannai |
| Greek | 1-chronicles 14:5 | 4, 6 | Empty | Baar, Ektae |
| Greek | 1-chronicles 14:6 | 5, 7 | Empty | Nageth, Naphath |
| Greek | 1-chronicles 14:7 | 6, 8 | Empty | Elisamae, Balegdae |
| Greek | 1-chronicles 24:12 | 13 | Positive | eleventh Eliabiei, twelfth Jakim |
| Greek | 1-chronicles 24:13 | 12, 14 | Positive | thirteenth Ochchopha, fourteenth Gelba |
| Greek | 1-chronicles 25:17 | 16 | Positive | tenth, Emei |
| Greek | 1-chronicles 25:19 | 20 | Positive | twelfth, Haria |
| Greek | 1-chronicles 25:20 | 19 | Positive | thirteenth, Subael |
| Greek | 1-chronicles 25:22 | 23 | Positive | fifteenth, Ereimoth |
| Greek | isaiah 3:21 | 20, 22 | Zero | purple-bordered and purple-woven clothes |
| Greek | numbers 26:20 | 19, 21 | Zero | Jashub, Jashubites |
| Greek | numbers 26:25 | 24, 26 | Zero | Ozni, Oznites |
| Greek | numbers 26:29 | 28, 30 | Zero | Heber, Heberites |
| Greek | numbers 26:40 | 39 | Positive | Eden, Edenites |
| Greek | numbers 26:43 | 42, 44 | Zero | Shupham, Shuphamites |
| Greek | numbers 26:49 | 48, 50 | Zero | Jezer, Jezerites |
| Greek | numbers 33:19 | 20 | Positive | Rithmah → Rimmon-perez |
| Greek | numbers 33:20 | 19 | Positive | Rimmon-perez → Lemona |
| Greek | numbers 33:21 | 22 | Positive | Lemona → Dessa |
| Greek | numbers 33:22 | 21, 23 | Positive | Dessa → Makellath |
| Greek | numbers 33:23 | 22, 24 | Positive | Makellath → Shepher |
| Greek | numbers 33:24 | 23, 25 | Positive | Shepher → Haradath |
| Greek | numbers 33:25 | 24, 26 | Positive | Haradath → Makheloth |
| Greek | numbers 33:26 | 25, 27 | Positive | Makheloth → Kataath |
| Greek | numbers 33:27 | 26, 28 | Positive | Kataath → Tarath |
| Greek | numbers 33:28 | 27, 29 | Positive | Tarath → Mithkah |
| Greek | numbers 33:29 | 28, 30 | Positive | Mithkah → Zalmonah |
| Greek | numbers 33:30 | 29, 31 | Positive | Zalmonah → Moseroth |
| Greek | numbers 33:31 | 30 | Positive | Moseroth → Banaia |
| Greek | numbers 33:32 | 33 | Positive | Banaia → Mount Gadgad |
| Greek | numbers 33:33 | 32 | Positive | Mount Gadgad → Setebatha |
| Greek | numbers 33:42 | 43 | Positive | Zalmonah → Phino |
| Greek | numbers 33:43 | 42 | Positive | Phino → Soboth |
| Greek | song-of-songs 1:14 | 13, 15 | Empty | vineyards of En Gedi |
| Greek | matthew 24:41 | 40 | Positive | women at the mill |
| Greek | romans 1:31 | 30, 32 | Empty | absence of affection and mercy |
| Greek | 2-timothy 3:3 | 2, 4 | Empty | slander and lack of self-control |
| Greek | jude 1:22 | 21, 23 | Zero | mercy for doubters |
| Greek | deuteronomy 14:5 | 4, 6 | Empty | gazelle and oryx |
| Greek | deuteronomy 14:15 | 13, 16 | Empty | ostrich and gull |
| Greek | deuteronomy 14:16 | 15, 17 | Empty | heron and ibis |
| Greek | 2-samuel 5:15 | 14, 16 | Empty | Ebear, Elisus |
| Greek | 2-samuel 23:28 | 27, 29 | Zero | Ellon, Ahohite |
| Greek | 2-samuel 23:31 | 29, 32 | Empty | Asboth, Bardiamite |
| Greek | ezra 2:44 | 45 | Positive | Kades, Soel |
| Greek | ezra 2:45 | 44 | Positive | Labano, Hagabah |
| Greek | ezra 2:47 | 48 | Positive | Keded, Gael |
| Greek | ezra 2:48 | 47, 49 | Positive | Rason, Nekoda |
| Greek | ezra 2:49 | 48, 50 | Positive | Uzza, Phison |
| Greek | ezra 2:50 | 49, 51 | Positive | Asnah, Manoemein |
| Greek | ezra 2:51 | 50, 52 | Positive | Bakkuk, Hapheika |
| Greek | ezra 2:52 | 51, 53 | Positive | Basadoe, Mauda |
| Greek | ezra 2:53 | 52, 54 | Positive | Barkos, Temah |
| Greek | ezra 2:54 | 53, 55 | Positive | Nasus, Hatupha |
| Greek | ezra 2:55 | 54, 56 | Positive | Abdesel, Sotai |
| Greek | ezra 2:56 | 55 | Positive | Jaalah, Darkon |
| Greek | ezra 7:3 | 4 | Positive | Samariah, Esriah |
| Greek | ezra 7:4 | 3 | Positive | Zerahiah, Saouia |
| Greek | ezra 10:32 | 31, 33 | Empty | Benjamin, Baluch |
| Greek | ezra 10:36 | 35, 37 | Empty | Vaniah, Meremoth |
| Greek | ezra 10:40 | 39, 41 | Empty | Machadnabu, Shashai |
| Greek | ezra 10:41 | 40, 42 | Zero | Azarel, Shelemiah |
| Greek | job 4:4 | 3, 5 | Zero | weak knees strengthened |
| Greek | job 38:31 | 30, 32 | Zero | Pleiades and Orion |
| Greek | job 40:26 | 25 | Positive | ring through the nostril and clasp through the lip |
| Hebrew | genesis 10:17 | 16, 18 | Empty | Hivite, Arkite |
| Hebrew | genesis 10:27 | 26, 28 | Zero | Hadoram, Uzal |
| Hebrew | genesis 12:9 | 8, 10 | Empty | Abram travels toward the Negev |
| Hebrew | genesis 25:14 | 13, 15 | Empty | Mishma, Dumah |
| Hebrew | genesis 25:15 | 14, 16 | Empty | Hadad, Tema |
| Hebrew | genesis 49:23 | 22, 24 | Zero | archers attack Joseph |
| Hebrew | joshua 12:18 | 17, 19 | Positive | Aphek, Lasharon |
| Hebrew | joshua 13:18 | 17, 19 | Empty | Jahaz, Kedemoth |
| Hebrew | joshua 15:22 | 21, 23 | Empty | Kinah, Dimonah |
| Hebrew | joshua 15:23 | 22, 24 | Empty | Kedesh, Hazor |
| Hebrew | joshua 15:27 | 26, 28 | Zero | Hazar-gaddah, Heshmon |
| Hebrew | joshua 15:29 | 28, 30 | Empty | Baalah, Iim |
| Hebrew | joshua 15:30 | 29, 31 | Zero | Eltolad, Chesil |
| Hebrew | joshua 15:31 | 30, 32 | Empty | Ziklag, Madmannah |
| Hebrew | joshua 15:33 | 32, 34 | Zero | Eshtaol, Zorah |
| Hebrew | joshua 15:34 | 33, 35 | Zero | Zanoah, En-gannim |
| Hebrew | joshua 15:35 | 34, 36 | Empty | Jarmuth, Adullam |
| Hebrew | joshua 15:38 | 37, 39 | Empty | Dilean, Mizpeh |
| Hebrew | joshua 15:40 | 39, 41 | Empty | Cabbon, Lahmas |
| Hebrew | joshua 15:43 | 42, 44 | Empty | Iphtah, Ashnah |
| Hebrew | joshua 15:50 | 49, 51 | Empty | Anab, Eshtemoh |
| Hebrew | joshua 15:52 | 51, 53 | Empty | Arab, Rumah |
| Hebrew | joshua 15:53 | 52, 54 | Zero | Janum, Beth-tappuah |
| Hebrew | joshua 15:56 | 55, 57 | Empty | Jezreel, Jokdeam |
| Hebrew | joshua 18:23 | 22, 24 | Empty | Avvim, Parah |
| Hebrew | joshua 18:26 | 25, 27 | Empty | Mizpeh, Chephirah |
| Hebrew | joshua 18:27 | 26, 28 | Empty | Rekem, Irpeel |
| Hebrew | joshua 19:3 | 2, 4 | Empty | Hazar-shual, Balah |
| Hebrew | joshua 19:4 | 3, 5 | Empty | Eltolad, Bethul |
| Hebrew | joshua 19:5 | 4, 6 | Zero | Ziklag, Beth-marcaboth |
| Hebrew | joshua 19:19 | 18, 20 | Empty | Hapharaim, Shion |
| Hebrew | joshua 19:20 | 19, 21 | Empty | Rabbith, Kishion |
| Hebrew | joshua 19:21 | 20, 22 | Zero | Remeth, En-gannim |
| Hebrew | joshua 19:26 | 25, 27 | Empty | Allammelech, Amad |
| Hebrew | joshua 19:36 | 35, 37 | Zero | Adamah, Ramah |
| Hebrew | joshua 19:42 | 41, 43 | Empty | Shaalabbin, Aijalon |
| Hebrew | joshua 19:44 | 43, 45 | Empty | Eltekeh, Gibbethon |
| Hebrew | nehemiah 7:47 | 48 | Positive | Keros, Sia |
| Hebrew | nehemiah 7:48 | 47 | Positive | Lebanah, Hagaba |
| Hebrew | nehemiah 7:52 | 53 | Positive | Besai, Meunim |
| Hebrew | nehemiah 7:53 | 52, 54 | Positive | Bakbuk, Hakupha |
| Hebrew | nehemiah 7:54 | 53 | Positive | Bazlith, Mehida |
| Hebrew | nehemiah 10:14 | 13, 15 | Zero | Hodiah, Beninu |
| Hebrew | nehemiah 10:19 | 18, 20 | Empty | Hodiah, Hashum |
| Hebrew | nehemiah 10:25 | 24, 26 | Empty | Hallohesh, Pilha |
| Hebrew | nehemiah 11:26 | 25, 27 | Empty | Jeshua, Moladah |
| Hebrew | nehemiah 11:28 | 27, 29 | Empty | Ziklag, Meconah |
| Hebrew | nehemiah 11:34 | 33, 35 | Empty | Hadid, Zeboim |
| Hebrew | nehemiah 11:35 | 34, 36 | Empty | Lod, Ono |
| Hebrew | nehemiah 12:5 | 4, 6 | Empty | Mijamin, Maadiah |
| Hebrew | nehemiah 12:15 | 14, 16 | Empty | Harim, Adna |
| Hebrew | nehemiah 12:20 | 19, 21 | Zero | Sallai, Kallai |
| Hebrew | psalms 17:5 | 4, 6 | Zero | tracks held and feet kept from slipping |
| Hebrew | psalms 17:7 | 6, 8 | Zero | right hand saves those seeking refuge |
| Hebrew | psalms 35:9 | 8, 10 | Zero | soul rejoices in deliverance |
| Hebrew | psalms 37:15 | 14, 16 | Zero | swords enter their owners’ hearts |
| Hebrew | psalms 38:6 | 5, 7 | Zero | festering wounds |
| Hebrew | psalms 39:3 | 2, 4 | Empty | silence stirs up pain |
| Hebrew | psalms 44:11 | 10, 12 | Zero | retreat and plunder |
| Hebrew | psalms 49:13 | 12, 14 | Zero | man in splendor compared with perishing beasts |
| Hebrew | psalms 51:9 | 8, 10 | Empty | hyssop and snow |
| Hebrew | psalms 52:4 | 3, 5 | Zero | tongue like a sharpened razor |
| Hebrew | psalms 54:3 | 4 | Positive | appeal for salvation by the divine name |
| Hebrew | psalms 55:14 | 13, 15 | Zero | companion of equal rank |
| Hebrew | psalms 65:11 | 10, 12 | Zero | furrows, ridges and showers |
| Hebrew | psalms 66:11 | 10, 12 | Zero | net and weight on the loins |
| Hebrew | psalms 71:21 | 20, 22 | Empty | greatness increased and comfort restored |
| Hebrew | psalms 74:4 | 3, 5 | Zero | roaring foes plant their signs |
| Hebrew | psalms 78:33 | 32, 34 | Zero | days end in emptiness and years in terror |
| Hebrew | psalms 78:47 | 46, 48 | Zero | hail strikes vines and frost strikes sycamores |
| Hebrew | psalms 78:48 | 47, 49 | Zero | hail strikes cattle and lightning strikes herds |
| Hebrew | psalms 78:57 | 56, 58 | Empty | an unreliable bow |
| Hebrew | psalms 78:58 | 57, 59 | Empty | high places and carved images |
| Hebrew | psalms 80:14 | 13, 15 | Zero | boar ravages the vineyard |
| Hebrew | psalms 82:7 | 6, 8 | Zero | death like mortals, fall like princes |
| Hebrew | psalms 89:1 | 2 | Zero | Ethan’s superscription |
| Hebrew | psalms 89:24 | 23, 25 | Zero | foes crushed before him |
| Hebrew | psalms 91:6 | 5, 7 | Zero | pestilence in darkness and destruction at noon |
| Hebrew | psalms 95:1 | 2 | Positive | shouting to the rock of salvation |
| Hebrew | psalms 97:12 | 11 | Positive | righteous give thanks for holiness |
| Hebrew | psalms 104:21 | 20, 22 | Empty | young lions hunt for food |
| Hebrew | psalms 106:12 | 11, 13 | Empty | believe the words and sing praise |
| Hebrew | psalms 107:29 | 28, 30 | Empty | storm and waves stilled |
| Hebrew | psalms 109:24 | 23, 25 | Zero | fasting weakens knees and flesh |
| Hebrew | psalms 109:29 | 28, 30 | Empty | accusers wear shame like clothing |
| Hebrew | psalms 115:11 | 10 | Positive | those who fear the LORD. v. 10 addresses Aaron’s house. |
| Hebrew | psalms 118:8 | 9 | Positive | trust in human beings |
| Hebrew | psalms 118:9 | 8 | Positive | trust in nobles |
| Hebrew | psalms 118:11 | 10 | Positive | encircling repeated twice. v. 10 names the nations. |
| Hebrew | psalms 118:13 | 12, 14 | Empty | pushed toward a fall |
| Hebrew | psalms 119:15 | 14, 16 | Empty | meditation on precepts and paths |
| Hebrew | psalms 119:21 | 20, 22 | Empty | arrogant wanderers rebuked |
| Hebrew | psalms 119:53 | 52, 54 | Empty | indignation at those abandoning the law |
| Hebrew | psalms 119:117 | 116, 118 | Zero | support for salvation and constant regard for statutes |
| Hebrew | psalms 119:140 | 139, 141 | Zero | refined word loved by the servant |
| Hebrew | psalms 119:146 | 145, 147 | Zero | call for rescue to keep testimonies |
| Hebrew | psalms 119:147 | 146, 148 | Zero | plea before dawn |
| Hebrew | psalms 119:154 | 153, 155 | Empty | plead the speaker’s case and redeem him |
| Hebrew | psalms 123:4 | 3 | Zero | mockery by the complacent |
| Hebrew | psalms 126:5 | 4, 6 | Zero | sowing in tears and reaping in joy, in the plural |
| Hebrew | psalms 129:7 | 6, 8 | Zero | reapers’ empty hands |
| Hebrew | psalms 132:7 | 6, 8 | Zero | bowing at the footstool |
| Hebrew | psalms 132:16 | 15, 17 | Empty | priests clothed in salvation |
| Hebrew | psalms 136:24 | 25 | Positive | deliverance from adversaries |
| Hebrew | psalms 145:6 | 5, 7 | Zero | power of fearsome deeds and greatness retold |
| Hebrew | psalms 150:1 | 2 | Zero | sanctuary and firmament |
| Hebrew | psalms 150:4 | 3, 5 | Empty | drum, dance, strings and flute |
| Hebrew | psalms 150:5 | 4, 6 | Zero | resounding cymbals |
| Hebrew | daniel 2:33 | 32, 34 | Zero | iron legs and feet of mixed material |
| Hebrew | daniel 3:21 | 20, 22 | Empty | bound men cast in wearing their clothes |
| Hebrew | daniel 3:23 | 22, 24 | Zero | three named men fall bound into the furnace |
| Hebrew | daniel 5:4 | 3, 5 | Empty | drinking and praising gods of metal, wood and stone |
| Hebrew | daniel 5:25 | 24, 26 | Zero | words of the inscription |
| Hebrew | daniel 5:27 | 26, 28 | Empty | weighed on scales and found deficient |
| Hebrew | daniel 6:1 | 2 | Zero | Darius receives the kingdom at about sixty-two |
| Hebrew | daniel 6:12 | 11, 13 | Zero | men discover Daniel at prayer |
| Hebrew | jonah 2:9 | 8, 10 | Zero | devotees of vanities abandon loyal love |
| Hebrew | exodus 25:5 | 4, 6 | Zero | dyed ram skins, tachash hides and acacia |
| Hebrew | exodus 35:7 | 6, 8 | Zero | dyed ram skins, tachash hides and acacia |
| Hebrew | exodus 35:9 | 8, 10 | Zero | onyx and setting stones for the breastpiece |
| Hebrew | esther 9:7 | 6, 8 | Empty | Parshandatha, Dalphon |
| Hebrew | esther 9:8 | 7, 9 | Empty | Poratha, Adalia |
| Hebrew | proverbs 2:16 | 15, 17 | Zero | rescue from the stranger with smooth speech |
| Hebrew | proverbs 3:8 | 7, 9 | Zero | navel and bones |
| Hebrew | proverbs 5:11 | 10, 12 | Empty | groaning as the body wastes away |
| Hebrew | proverbs 6:8 | 7, 9 | Empty | summer provisioning and the harvest |
| Hebrew | proverbs 6:13 | 12, 14 | Empty | winking, foot and finger signals |
| Hebrew | proverbs 7:5 | 4, 6 | Zero | guard against the stranger with smooth speech |
| Hebrew | proverbs 8:5 | 4, 6 | Zero | simple and foolish urged to gain discernment |
| Hebrew | proverbs 8:21 | 20, 22 | Zero | inheritance and filled storehouses |
| Hebrew | proverbs 9:3 | 2, 4 | Zero | servant girls sent and summons from city heights |
| Hebrew | proverbs 11:16 | 15, 17 | Zero | gracious woman and ruthless men |
| Hebrew | proverbs 20:30 | 29 | Zero | bruises and blows |
| Hebrew | proverbs 23:32 | 31, 33 | Empty | serpent and viper bite |
| Hebrew | proverbs 25:15 | 14, 16 | Zero | patience before a ruler and a gentle tongue |
| Hebrew | proverbs 26:18 | 17, 19 | Empty | firebrands and arrows |
| Hebrew | proverbs 27:5 | 4, 6 | Zero | open reproof and hidden love |
| Hebrew | proverbs 27:6 | 5, 7 | Empty | wounds of a friend and kisses of an enemy |
| Hebrew | proverbs 27:12 | 11, 13 | Zero | prudent person takes shelter |
| Hebrew | proverbs 30:26 | 25 | Positive | hyraxes live in cliffs |
| Hebrew | proverbs 31:14 | 13, 15 | Zero | merchant vessels bringing food |
| Hebrew | proverbs 31:17 | 16, 18 | Zero | girding the waist and strengthening arms |
| Hebrew | proverbs 31:19 | 18, 20 | Zero | distaff and spindle |
| Hebrew | leviticus 11:30 | 29, 31 | Empty | gecko and skink |
| Hebrew | leviticus 14:56 | 55, 57 | Empty | swelling, rash and bright spot |
| Hebrew | ruth 4:21 | 20, 22 | Zero | Salmon → Boaz → Obed |
| Hebrew | 1-chronicles 1:16 | 15, 17 | Empty | Arvadites, Zemarites |
| Hebrew | 1-chronicles 1:21 | 20, 22 | Empty | Hadoram, Uzal |
| Hebrew | 1-chronicles 1:30 | 29, 31 | Zero | Mishma, Dumah |
| Hebrew | 1-chronicles 2:37 | 36 | Positive | Ephlal, Obed |
| Hebrew | 1-chronicles 3:6 | 5, 7 | Zero | Ibhar, Elishama |
| Hebrew | 1-chronicles 3:7 | 6, 8 | Zero | Nogah, Nepheg |
| Hebrew | 1-chronicles 3:18 | 17, 19 | Empty | Malchiram, Shenazzar |
| Hebrew | 1-chronicles 4:29 | 28, 30 | Empty | Bilhah, Ezem |
| Hebrew | 1-chronicles 4:30 | 29, 31 | Empty | Bethuel, Hormah |
| Hebrew | 1-chronicles 4:36 | 35, 37 | Empty | Elioenai, Jaakobah |
| Hebrew | 1-chronicles 8:5 | 4, 6 | Empty | Gera, Shephuphan |
| Hebrew | 1-chronicles 8:14 | 13, 15 | Empty | Ahio, Shashak |
| Hebrew | 1-chronicles 8:15 | 14, 16 | Empty | Zebadiah, Arad |
| Hebrew | 1-chronicles 8:19 | 18, 20 | Empty | Jakim, Zichri |
| Hebrew | 1-chronicles 8:20 | 19, 21 | Empty | Elienai, Zillethai |
| Hebrew | 1-chronicles 8:22 | 21, 23 | Zero | Ishpan, Eber |
| Hebrew | 1-chronicles 8:23 | 22, 24 | Empty | Abdon, Zichri |
| Hebrew | 1-chronicles 8:24 | 23, 25 | Empty | Hananiah, Elam |
| Hebrew | 1-chronicles 8:31 | 30, 32 | Empty | Gedor, Ahio |
| Hebrew | 1-chronicles 11:27 | 26, 28 | Empty | Shammoth, Harorite |
| Hebrew | 1-chronicles 11:29 | 28, 30 | Empty | Sibbecai, Hushathite |
| Hebrew | 1-chronicles 11:47 | 46 | Empty | Obed, Jaasiel |
| Hebrew | 1-chronicles 12:6 | 5, 7 | Empty | Eluzai, Jerimoth |
| Hebrew | 1-chronicles 14:5 | 4, 6 | Empty | Ibhar, Elishua |
| Hebrew | 1-chronicles 14:6 | 5, 7 | Zero | Nogah, Nepheg |
| Hebrew | 1-chronicles 14:7 | 6, 8 | Empty | Elishama, Beeliada |
| Hebrew | 1-chronicles 15:23 | 22, 24 | Zero | Berechiah, Elkanah |
| Hebrew | 1-chronicles 24:11 | 10, 12 | Empty | ninth Jeshua, tenth Shecaniah |
| Hebrew | 1-chronicles 24:16 | 15, 17 | Zero | nineteenth Pethahiah, twentieth Jehezkel |
| Hebrew | 1-chronicles 24:17 | 18 | Positive | twenty-first Jachin, twenty-second Gamul |
| Hebrew | 1-chronicles 24:18 | 17 | Positive | twenty-third Delaiah, twenty-fourth Maaziah |
| Hebrew | 1-chronicles 24:27 | 26 | Positive | Shoham, Zaccur |
| Hebrew | 1-chronicles 25:24 | 23 | Positive | seventeenth, Joshbekashah |
| Hebrew | 1-chronicles 25:28 | 29 | Positive | twenty-first, Hothir |
| Hebrew | 1-chronicles 25:29 | 28, 30 | Positive | twenty-second, Giddalti |
| Hebrew | 1-chronicles 25:30 | 29 | Positive | twenty-third, Mahazioth |
| Hebrew | 1-chronicles 26:23 | 22, 24 | Empty | Amramites, Izharites |
| Hebrew | isaiah 2:18 | 17, 19 | Empty | idols disappear |
| Hebrew | isaiah 3:19 | 18, 20 | Empty | ear drops and bracelets |
| Hebrew | isaiah 3:20 | 19, 21 | Zero | ankle chains and scent bottles |
| Hebrew | isaiah 3:21 | 20, 22 | Zero | rings for the nose |
| Hebrew | isaiah 3:22 | 21, 23 | Empty | mantles and purses |
| Hebrew | isaiah 3:23 | 22, 24 | Empty | mirrors and turbans |
| Hebrew | isaiah 8:16 | 15, 17 | Zero | bind the testimony and seal instruction |
| Hebrew | isaiah 19:9 | 8, 10 | Zero | flax workers and weavers |
| Hebrew | isaiah 22:19 | 18, 20 | Empty | expulsion from office |
| Hebrew | isaiah 44:27 | 26, 28 | Zero | deep and rivers made dry |
| Hebrew | isaiah 46:5 | 4, 6 | Empty | questions of likeness and equality |
| Hebrew | joel 1:4 | 3, 5 | Zero | successive locusts eat what remains |
| Hebrew | numbers 1:12 | 11, 13 | Positive | Dan, Ahiezer |
| Hebrew | numbers 1:13 | 12, 14 | Positive | Asher, Pagiel |
| Hebrew | numbers 1:14 | 13, 15 | Positive | Gad, Eliasaph |
| Hebrew | numbers 1:15 | 14 | Positive | Naphtali, Ahira |
| Hebrew | numbers 10:26 | 27 | Positive | Asher’s commander Pagiel |
| Hebrew | numbers 21:19 | 18, 20 | Zero | Mattanah → Nahaliel → Bamoth |
| Hebrew | numbers 26:16 | 17 | Positive | Ozni, Oznites |
| Hebrew | numbers 26:17 | 16 | Positive | Arod, Arodites |
| Hebrew | numbers 26:32 | 31 | Positive | Shemida, Shemidaites |
| Hebrew | numbers 33:15 | 16 | Positive | Rephidim → wilderness of Sinai |
| Hebrew | numbers 33:16 | 15 | Positive | wilderness of Sinai → Kibroth-hattaavah |
| Hebrew | numbers 33:17 | 18 | Positive | Kibroth-hattaavah → Hazeroth |
| Hebrew | numbers 33:18 | 17 | Positive | Hazeroth → Rithmah |
| Hebrew | numbers 33:23 | 24 | Positive | Kehelathah → Mount Shepher |
| Hebrew | numbers 33:24 | 23 | Positive | Mount Shepher → Haradah |
| Hebrew | numbers 33:29 | 30 | Positive | Mithkah → Hashmonah |
| Hebrew | numbers 33:30 | 29, 31 | Positive | Hashmonah → Moseroth |
| Hebrew | numbers 33:31 | 30, 32 | Positive | Moseroth → Bene-jaakan |
| Hebrew | numbers 33:32 | 31, 33 | Positive | Bene-jaakan → Hor-haggidgad |
| Hebrew | numbers 33:33 | 32, 34 | Positive | Hor-haggidgad → Jotbathah |
| Hebrew | numbers 33:34 | 33 | Positive | Jotbathah → Abronah |
| Hebrew | numbers 33:42 | 43 | Positive | Zalmonah → Punon |
| Hebrew | numbers 33:43 | 42 | Positive | Punon → Oboth |
| Hebrew | numbers 33:45 | 46 | Positive | Iyim → Dibon-gad |
| Hebrew | numbers 33:46 | 45 | Positive | Dibon-gad → Almon-diblathaim |
| Hebrew | numbers 34:27 | 26 | Positive | Asher, Ahihud |
| Hebrew | 1-samuel 8:15 | 14, 16 | Zero | tithe of grain and vineyards |
| Hebrew | 1-samuel 13:21 | 20, 22 | Zero | a pim for sharpening tools |
| Hebrew | 1-samuel 30:28 | 27, 29 | Empty | Aroer, Siphmoth |
| Hebrew | 1-samuel 30:30 | 29, 31 | Zero | Hormah, Bor-ashan |
| Hebrew | song-of-songs 4:3 | 2, 4 | Zero | scarlet lips and pomegranate cheek |
| Hebrew | song-of-songs 5:10 | 9, 11 | Empty | ruddy beloved distinguished among ten thousand |
| Hebrew | song-of-songs 5:13 | 12, 14 | Zero | spiced cheeks and lily lips |
| Hebrew | song-of-songs 6:7 | 6, 8 | Empty | pomegranate cheek behind a veil |
| Hebrew | song-of-songs 8:13 | 12, 14 | Empty | garden companions listen for the voice |
| Hebrew | deuteronomy 14:5 | 4, 6 | Zero | gazelle and oryx |
| Hebrew | deuteronomy 32:16 | 15, 17 | Empty | alien gods provoke jealousy |
| Hebrew | deuteronomy 32:33 | 32, 34 | Zero | wine as serpent venom |
| Hebrew | 2-samuel 23:35 | 34, 36 | Empty | Hezrai, Carmelite |
| Hebrew | ezra 2:47 | 46, 48 | Positive | Giddel, Gahar |
| Hebrew | ezra 2:50 | 51 | Positive | Asnah, Meunim |
| Hebrew | ezra 2:51 | 50, 52 | Positive | Bakbuk, Hakupha |
| Hebrew | ezra 2:52 | 51 | Positive | Bazluth, Mehida |
| Hebrew | ezra 4:18 | 17, 19 | Zero | petitioning officials’ letter read aloud before the king |
| Hebrew | ezra 8:16 | 15, 17 | Zero | Eliezer, Ariel |
| Hebrew | ezra 10:40 | 39, 41 | Empty | Machnadebai, Shashai |
| Hebrew | job 4:4 | 3, 5 | Empty | words steady the stumbling and their knees |
| Hebrew | job 5:11 | 10, 12 | Zero | lowly and mourners raised |
| Hebrew | job 6:26 | 25, 27 | Zero | despairing words compared to wind |
| Hebrew | job 7:2 | 1, 3 | Empty | slave longing for shade and hireling for pay |
| Hebrew | job 7:14 | 13, 15 | Empty | dreams and visions terrify |
| Hebrew | job 7:18 | 17, 19 | Empty | inspection every morning |
| Hebrew | job 9:9 | 8, 10 | Zero | Bear, Orion and Pleiades |
| Hebrew | job 12:17 | 16, 18 | Empty | counselors stripped and judges made fools |
| Hebrew | job 18:7 | 6, 8 | Empty | strides shortened and own counsel brings downfall |
| Hebrew | job 18:10 | 9, 11 | Zero | noose hidden on the path |
| Hebrew | job 18:12 | 11, 13 | Zero | strength starves and disaster waits |
| Hebrew | job 19:14 | 13, 15 | Empty | kin withdraw and acquaintances forget |
| Hebrew | job 24:2 | 1, 3 | Empty | boundary markers shifted and flocks taken |
| Hebrew | job 30:4 | 3, 5 | Zero | saltwort and broom roots |
| Hebrew | job 30:6 | 5, 7 | Zero | shelter in ravines and rock hollows |
| Hebrew | job 30:14 | 13, 15 | Zero | entry through a wide breach |
| Hebrew | job 30:18 | 17, 19 | Zero | clothing grips like a collar |
| Hebrew | job 30:30 | 29, 31 | Zero | blackened skin and burning bones |
| Hebrew | job 31:22 | 21, 23 | Zero | shoulder torn loose and arm broken |
| Hebrew | job 35:9 | 8, 10 | Zero | victims cry out against the powerful |
| Hebrew | job 37:8 | 7, 9 | Zero | wild animals enter their dens |
| Hebrew | job 39:3 | 2, 4 | Empty | crouching to bear young |
| Hebrew | job 39:18 | 17, 19 | Zero | bird laughs at horse and rider |
| Hebrew | job 39:26 | 25, 27 | Empty | hawk spreads wings south |
| Hebrew | job 40:22 | 21, 23 | Zero | lotus shade and streamside willows |
| Hebrew | job 40:26 | 25, 27 | Empty | reed cord through the nose |
| Hebrew | job 41:17 | 16, 18 | Empty | the mighty recoil at his rising |
| Hebrew | job 41:22 | 21, 23 | Zero | potsherds and a threshing sledge on mud |
| Hebrew | lamentations 3:6 | 5, 7 | Zero | sitting in darkness among the dead |
| Hebrew | lamentations 3:15 | 14, 16 | Empty | bitter herbs and wormwood |
| Hebrew | lamentations 3:16 | 15, 17 | Zero | teeth on gravel and face in ashes |
| Hebrew | lamentations 4:7 | 6, 8 | Empty | snow, milk, coral and lapis lazuli |
| Hebrew | ezekiel 26:9 | 8, 10 | Zero | battering ram strikes walls |
| Hebrew | ezekiel 27:28 | 27, 29 | Zero | helmsmen’s cry shakes the environs |
| Hebrew | ezekiel 48:3 | 4 | Positive | Naphtali’s share alongside Asher |
| Latin | genesis 10:27 | 26, 28 | Empty | Hadoram, Uzal |
| Latin | genesis 15:19 | 18, 20 | Empty | Kenites, Kenizzites |
| Latin | genesis 15:21 | 20 | Empty | Amorites, Canaanites |
| Latin | joshua 12:17 | 16 | Positive | Tappuah, Hepher |
| Latin | joshua 13:18 | 17, 19 | Empty | Jahaz, Kedemoth |
| Latin | joshua 15:22 | 21, 23 | Empty | Kinah, Dimonah |
| Latin | joshua 15:26 | 25, 27 | Empty | Amam, Shema |
| Latin | joshua 15:27 | 26, 28 | Empty | Hazar-gaddah, Heshmon |
| Latin | joshua 15:29 | 28, 30 | Empty | Baalah, Iim |
| Latin | joshua 15:30 | 29, 31 | Empty | Eltolad, Chesil |
| Latin | joshua 15:34 | 33, 35 | Empty | Zanoah, En-gannim |
| Latin | joshua 15:35 | 34, 36 | Zero | Jarmuth, Adullam |
| Latin | joshua 15:37 | 36, 38 | Empty | Zenan, Hadashah |
| Latin | joshua 15:38 | 37, 39 | Empty | Dilean, Mizpeh |
| Latin | joshua 15:40 | 39, 41 | Empty | Cabbon, Lahmam |
| Latin | joshua 15:43 | 42, 44 | Empty | Iphtah, Ashnah |
| Latin | joshua 15:50 | 49, 51 | Empty | Anab, Eshtemoh |
| Latin | joshua 15:52 | 51, 53 | Empty | Arab, Rumah |
| Latin | joshua 15:53 | 52, 54 | Empty | Janum, Beth-tappuah |
| Latin | joshua 18:23 | 22, 24 | Empty | Avvim, Parah |
| Latin | joshua 18:26 | 25, 27 | Empty | Mizpeh, Chephirah |
| Latin | joshua 19:3 | 2, 4 | Empty | Hazar-shual, Balah |
| Latin | joshua 19:4 | 3, 5 | Empty | Eltolad, Bethul |
| Latin | joshua 19:19 | 18, 20 | Empty | Hapharaim, Shion |
| Latin | joshua 19:20 | 19, 21 | Empty | Rabbith, Kishion |
| Latin | joshua 19:21 | 20, 22 | Empty | Remeth, En-gannim |
| Latin | joshua 19:43 | 42, 44 | Empty | Elon, Timnah |
| Latin | joshua 19:44 | 43, 45 | Empty | Eltekeh, Gibbethon |
| Latin | joshua 19:45 | 44, 46 | Empty | Jehud and Gath-rimmon |
| Latin | joshua 21:14 | 13, 15 | Zero | Jattir, Eshtemoa |
| Latin | joshua 21:15 | 14, 16 | Empty | Holon, Debir |
| Latin | nehemiah 7:52 | 53 | Positive | Besai, Meunim |
| Latin | nehemiah 7:53 | 52, 54 | Positive | Bakbuk, Hakupha |
| Latin | nehemiah 7:54 | 53 | Positive | Bazluth, Mehida |
| Latin | nehemiah 10:4 | 3, 5 | Empty | Hattush, Shebaniah |
| Latin | nehemiah 10:5 | 4, 6 | Empty | Harim, Meremoth |
| Latin | nehemiah 10:16 | 15, 17 | Empty | Adonijah, Bigvai |
| Latin | nehemiah 10:17 | 16, 18 | Empty | Ater, Hezekiah |
| Latin | nehemiah 10:18 | 17, 19 | Empty | Hodiah, Hashum |
| Latin | nehemiah 10:24 | 23, 25 | Empty | Hallohesh, Pilha |
| Latin | nehemiah 11:26 | 25, 27 | Empty | Jeshua, Moladah |
| Latin | nehemiah 11:34 | 33, 35 | Empty | Hadid, Zeboim |
| Latin | nehemiah 12:2 | 1, 3 | Empty | Amariah, Malluch |
| Latin | nehemiah 12:3 | 2, 4 | Empty | Shebaniah, Rehum |
| Latin | nehemiah 12:5 | 4, 6 | Empty | Mijamin, Maadiah |
| Latin | nehemiah 12:15 | 14, 16 | Empty | Harim, Adna |
| Latin | nehemiah 12:19 | 18, 20 | Empty | Joiarib, Mattenai |
| Latin | 1-thessalonians 5:20 | 19 | Positive | prophecies should receive a hearing |
| Latin | exodus 27:15 | 14 | Positive | the other side of the opening, after the first side in v. 14 |
| Latin | esther 9:7 | 6, 8 | Empty | Parshandatha, Dalphon |
| Latin | esther 9:8 | 7, 9 | Empty | Poratha, Adalia |
| Latin | esther 9:9 | 8, 10 | Empty | Parmashta, Arisai |
| Latin | leviticus 6:4 | 3, 5 | Empty | conviction of the offence |
| Latin | leviticus 11:17 | 16, 18 | Empty | eagle owl and ibis |
| Latin | leviticus 11:18 | 17, 19 | Empty | swan and pelican |
| Latin | leviticus 11:30 | 29, 31 | Empty | chameleon and mole |
| Latin | leviticus 13:8 | 7, 9 | Empty | pronouncement of uncleanness |
| Latin | 1-chronicles 1:15 | 14, 16 | Empty | Hivites, Arkites |
| Latin | 1-chronicles 1:16 | 15, 17 | Empty | Arvadites, Zemarites |
| Latin | 1-chronicles 1:21 | 20, 22 | Empty | Hadoram, Uzal |
| Latin | 1-chronicles 3:7 | 6, 8 | Empty | Nogah, Nepheg |
| Latin | 1-chronicles 4:29 | 28, 30 | Empty | Bilhah, Ezem |
| Latin | 1-chronicles 8:14 | 13, 15 | Empty | Ahio, Shashak |
| Latin | 1-chronicles 8:15 | 14, 16 | Empty | Zebadiah, Arad |
| Latin | 1-chronicles 8:26 | 25, 27 | Empty | Shamsherai, Shehariah |
| Latin | 1-chronicles 11:27 | 26, 28 | Empty | Shammoth, Harorite |
| Latin | 1-chronicles 11:29 | 28, 30 | Empty | Sibbecai, Hushathite |
| Latin | 1-chronicles 11:40 | 39, 41 | Zero | Ira, Ithrite |
| Latin | 1-chronicles 14:5 | 4, 6 | Empty | Ibhar, Elishua |
| Latin | 1-chronicles 24:15 | 14, 16 | Empty | seventeenth Hezir, eighteenth Happizzez |
| Latin | 1-chronicles 25:18 | 17, 19 | Positive | eleventh, Azarel |
| Latin | 1-chronicles 25:24 | 23 | Positive | seventeenth, Joshbekashah |
| Latin | 1-chronicles 26:23 | 22, 24 | Empty | Amramites, Izharites |
| Latin | isaiah 3:23 | 22, 24 | Empty | mirrors and headbands |
| Latin | matthew 24:41 | 40 | Positive | women at the mill |
| Latin | 2-timothy 4:10 | 9, 11 | Empty | Crescens to Galatia, Titus to Dalmatia |
| Latin | deuteronomy 5:19 | 18 | Positive | prohibition of theft |
| Latin | deuteronomy 6:12 | 11, 13 | Empty | eating to satisfaction |
| Latin | deuteronomy 14:5 | 4, 6 | Empty | oryx and giraffe |
| Latin | 2-samuel 5:15 | 14, 16 | Empty | Ibhar, Elishua |
| Latin | 2-samuel 23:38 | 37, 39 | Zero | Ira, Ithrite |
| Latin | ezra 2:47 | 46, 48 | Positive | Giddel, Gahar |
| Latin | ezra 2:50 | 51 | Positive | Asnah, Meunim |
| Latin | ezra 2:51 | 50, 52 | Positive | Bakbuk, Hakupha |
| Latin | ezra 2:52 | 51 | Positive | Bazluth, Mehida |
| Latin | ezra 10:35 | 34, 36 | Empty | Benaiah, Bedeiah |
| Latin | ezra 10:37 | 36, 38 | Empty | Mattaniah, Mattenai |
| Latin | ezra 10:40 | 39, 41 | Empty | Machnadebai, Shashai |
| Latin | ezra 10:41 | 40, 42 | Empty | Azarel, Shelemiah |
