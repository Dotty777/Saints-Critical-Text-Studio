# Lower-support neighboring verses in the alignment check

All **286 flagged rows retain their native order** when read alongside the proposed neighbor. They represent 57 Greek, 204 Hebrew/Aramaic and 25 Latin rows, or 285 distinct pairs. The Hebrew Psalm 106:4–5 pair was flagged in both directions. Verse 4 asks God to remember and attend to the speaker. Verse 5 gives the purpose of that request in a sequence of infinitives. No new translation defect was established in this order check.

I reproduced the lower-support preferences at `486dbb8d` using the [alignment check](check.py) functions and their original five held-out folds. Each listed source scored higher with the neighboring English verse than with its own English, with fewer than four supported tokens on at least one side of the native pair. I joined the original-language rows separately and verified that all 811 distinct within-chapter source/English rows inspected at or beside the flags matched the pinned originals and English. The table gives identifying cues in editorial paraphrase. They address verse identity, including when an English species name or a difficult phrase could merit a different rendering.

**Short phrases and chapter edges.** Greek 1 Chronicles 28:15 adds the lamps to the preceding inventory of lampstands. Hebrew Numbers 33:26–28 repeats the itinerary formula, but the town of departure and the town of arrival distinguish each stage. At the eleven chapter edges the tool tested only one neighbor. I also read the adjacent verse across the boundary for Greek Job 25:1, 26:1, 36:1, 41:1 and Hebrews 13:1, and for Hebrew Job 10:22, Psalm 38:23, Proverbs 2:22, 18:24, Song of Songs 7:1 and Isaiah 4:6. All eleven remained distinguishable. The short wording leaves no unresolved local ordering among these 286 preference flags. The [full result](RESULTS.md) separately counts ties, and the [higher-support triage](TRIAGE.md) covers the other 700 preferences.

## Reference and distinguishing cues

The chapter applies to both verse numbers. Support counts give source and English token counts eligible under the model, in that order.

| Edition | Native reference | Preferred neighbor | Support | Cue in the native verse and its English | Cue in the neighbor and its English |
| --- | --- | ---: | --- | --- | --- |
| Greek | Genesis 10:4 | 3 | 1/5 | Javan, Elishah and Tarshish | Gomer, Ashkenaz and Riphath |
| Greek | Genesis 22:22 | 21 | 1/0 | Chaszad through Bethuel | Ox the firstborn and his brother |
| Greek | Genesis 46:24 | 23 | 2/3 | Naphtali, Guni and Shillem | Dan and Hushim |
| Greek | Leviticus 11:19 | 20 | 3/4 | heron, hoopoe and bat | class of winged crawling creatures |
| Greek | Leviticus 13:48 | 47 | 3/7 | warp, woof and worked leather | affected linen or wool garment |
| Greek | Leviticus 14:56 | 57 | 1/3 | scar, mark and bright spot | instructions for distinguishing clean from unclean |
| Greek | Deuteronomy 14:17 | 18 | 3/5 | hawk, hoopoe and night raven | pelican and plover |
| Greek | 2 Samuel 23:25 | 24 | 1/0 | Saima the Rudaite | Asahel, Joab's brother |
| Greek | 2 Samuel 23:35 | 36 | 2/1 | Asarai the Carmelite | Gaal son of Nathan |
| Greek | 2 Samuel 23:38 | 37 | 1/0 | Ira and Gerab | Adaoi and Gadabiel |
| Greek | 1 Kings 7:41 | 42 | 3/5 | three beams and three tiers | square doors and spaces |
| Greek | 1 Chronicles 1:52 | 51 | 1/3 | Oholibamah, Elah and Pinon | Edomite chiefs beginning with Teman |
| Greek | 1 Chronicles 7:25 | 26 | 3/5 | Raphe, Saraph and Thalees | Laadan and Ammihud |
| Greek | 1 Chronicles 7:38 | 39 | 2/3 | Jether's sons include Iphina | Ola's sons include Orech |
| Greek | 1 Chronicles 12:7 | 8 | 2/1 | Elkanah and the Korahites | Elia and Zabidia |
| Greek | 1 Chronicles 24:16 | 15 | 2/3 | nineteenth and twentieth assignments | seventeenth and eighteenth assignments |
| Greek | 1 Chronicles 24:21 | 20 | 3/1 | Rehabiah and the chief | the remaining sons of Levi |
| Greek | 1 Chronicles 28:15 | 14 | 1/1 | brief dependent phrase specifying lamps | gold and silver weights, specifically the lampstands |
| Greek | 2 Chronicles 11:7 | 6 | 2/3 | Beth-zur, Socoh and Adullam | Bethseem, Apan and Tekoa |
| Greek | Ezra 2:43 | 44 | 2/2 | Nethinim, Suthia and Hasupha | Kades and Soel |
| Greek | Ezra 2:57 | 56 | 1/2 | Shephatiah and Hateia | Jaalah and Darkon |
| Greek | Ezra 2:58 | 57 | 3/8 | group total of 372 | list beginning with Shephatiah |
| Greek | Ezra 10:27 | 28 | 3/3 | Zathuia and Eliashib | Bebai and Johanan |
| Greek | Nehemiah 7:26 | 27 | 2/8 | Bethlehem 123, Atopha 56 | Anathoth 128 |
| Greek | Nehemiah 7:46 | 47 | 2/2 | Nethinim, Ziha and Hasupha | Kira and Asuia |
| Greek | Nehemiah 7:56 | 55 | 1/2 | Asia and Hatipha | Barkue and Sedirath |
| Greek | Nehemiah 7:59 | 58 | 1/2 | Shephatiah and Hegel | Jelel and Darkon |
| Greek | Esther 9:7 | 6 | 3/0 | list of names begins with Pharsan | the city's death toll |
| Greek | 2 Maccabees 3:23 | 24 | 3/7 | Heliodorus executes the decision | arrival with bodyguards at the treasury |
| Greek | Job 13:5 | 4 | 3/12 | silence would be wisdom | unjust physicians |
| Greek | Job 25:1 | 2 | 3/3 | Bildad begins his reply | opening of his speech |
| Greek | Job 26:1 | 2 | 2/3 | Job begins his reply | his question to the addressee |
| Greek | Job 28:16 | 17 | 2/10 | gold of Sophir, onyx and sapphire | gold and crystal |
| Greek | Job 36:1 | 2 | 3/3 | Elihu continues speaking | he asks his hearer to wait |
| Greek | Job 41:1 | 2 | 3/8 | question about marveling at what was said | question about fear |
| Greek | Psalms 101:7 | 8 | 1/11 | pelican and night raven | wakeful solitary sparrow |
| Greek | Psalms 117:13 | 14 | 3/11 | pushed toward a fall and upheld | the Lord as strength and song |
| Greek | Psalms 150:4 | 5 | 1/5 | timbrel, dance and strings | cymbals |
| Greek | Proverbs 2:14 | 13 | 3/6 | delighting in perversity | abandoning straight paths |
| Greek | Proverbs 3:20 | 21 | 2/7 | deeps split and clouds shed dew | son told to keep counsel |
| Greek | Proverbs 19:15 | 16 | 2/9 | cowardice and the idle person's hunger | keeping a command guards life |
| Greek | Ecclesiastes 3:4 | 5 | 3/6 | weeping, laughing, mourning and dancing | throwing and gathering stones |
| Greek | Wisdom of Solomon 2:8 | 9 | 2/8 | rosebuds before they wither | everyone shares in revelry |
| Greek | Wisdom of Solomon 11:11 | 10 | 2/8 | absent and present alike afflicted | a father testing his children |
| Greek | Wisdom of Solomon 17:3 | 4 | 2/17 | secret sins and the dark veil | inner chamber offers no safety |
| Greek | Sirach 5:11 | 10 | 3/9 | quick hearing and patient reply | steadfast understanding |
| Greek | Sirach 29:23 | 24 | 3/6 | content with little or much | moving from house to house |
| Greek | Sirach 39:12 | 13 | 2/15 | speaker filled like the full moon | holy sons told to listen and blossom |
| Greek | Matthew 20:11 | 10 | 3/9 | laborers grumble after being paid | first laborers expect more |
| Greek | Acts 20:15 | 14 | 3/15 | sailing past Chios to Samos | passenger boarded at Assos |
| Greek | 1 Corinthians 4:11 | 10 | 3/17 | hunger, thirst and ill treatment | fools contrasted with the wise |
| Greek | Philippians 3:2 | 3 | 3/4 | dogs, evil workers and mutilation | identity of the circumcision |
| Greek | Philippians 4:12 | 13 | 3/22 | humiliation and abundance | strength in the one empowering him |
| Greek | 1 Thessalonians 5:20 | 19 | 2/6 | prophecies and contempt | Spirit and extinguishing |
| Greek | 2 Timothy 3:4 | 3 | 2/8 | treachery, conceit and love of pleasure | lack of affection and self-control |
| Greek | 2 Timothy 4:19 | 18 | 2/5 | greetings to Prisca and Aquila | the Lord's deliverance |
| Greek | Hebrews 13:1 | 2 | 2/4 | brotherly love | hospitality to strangers |
| Hebrew | Genesis 22:22 | 21 | 1/0 | Chesed to Bethuel | Uz the firstborn and Buz |
| Hebrew | Genesis 30:39 | 40 | 2/4 | flocks breed near the rods and bear mottled young | Jacob separates the sheep |
| Hebrew | Genesis 31:19 | 18 | 3/14 | Laban shears sheep and Rachel steals idols | driving away livestock and possessions |
| Hebrew | Genesis 33:6 | 5 | 1/9 | servants and children bow | he sees the women and children |
| Hebrew | Genesis 36:27 | 26 | 2/5 | Ezer's sons include Bilhan | Dishan's sons include Hemdan |
| Hebrew | Genesis 36:41 | 40 | 2/2 | chiefs Oholibamah, Elah and Pinon | introduction to Esau's chiefs |
| Hebrew | Exodus 9:31 | 30 | 1/7 | flax and barley struck | Pharaoh and his servants addressed |
| Hebrew | Exodus 20:14 | 13 | 1/4 | adultery prohibited | murder prohibited |
| Hebrew | Exodus 20:16 | 15 | 3/10 | false witness prohibited | theft prohibited |
| Hebrew | Exodus 21:25 | 26 | 1/3 | burn, wound and welt | injury to a servant's eye |
| Hebrew | Exodus 34:13 | 12 | 3/12 | altars and standing stones destroyed | warning against making a covenant |
| Hebrew | Exodus 36:28 | 27 | 3/10 | two corner planks at the rear | west-facing rear planks |
| Hebrew | Exodus 39:28 | 27 | 2/5 | turban, caps and undergarments | linen tunics |
| Hebrew | Exodus 39:34 | 35 | 1/6 | skins and screen | ark and its poles |
| Hebrew | Exodus 40:4 | 3 | 2/10 | table and lampstand | ark and screen |
| Hebrew | Leviticus 11:17 | 16 | 2/3 | little owl and cormorant | ostrich and nighthawk |
| Hebrew | Leviticus 11:18 | 19 | 1/3 | barn owl and carrion vulture | stork and heron |
| Hebrew | Leviticus 21:20 | 19 | 1/9 | hunchback, eye and skin conditions | fractured extremity |
| Hebrew | Leviticus 25:21 | 22 | 2/16 | sixth-year blessing and three years' produce | sowing in the eighth year |
| Hebrew | Numbers 6:25 | 24 | 3/9 | face shining and grace | blessing and protection |
| Hebrew | Numbers 15:12 | 13 | 2/12 | quantity for each offering | obligation of every native |
| Hebrew | Numbers 25:17 | 16 | 2/6 | Midianites are to be treated as enemies | speech introduction to Moses |
| Hebrew | Numbers 28:21 | 22 | 2/10 | one-tenth for each of seven lambs | male goat for atonement |
| Hebrew | Numbers 28:29 | 30 | 1/8 | one-tenth for each of seven lambs | male goat for atonement |
| Hebrew | Numbers 33:20 | 19 | 3/8 | Rimmon-perez to Libnah | Rithmah to Rimmon-perez |
| Hebrew | Numbers 33:26 | 25 | 2/6 | Makheloth to Tahath | Haradah to Makheloth |
| Hebrew | Numbers 33:27 | 26 | 3/7 | Tahath to Terah | Makheloth to Tahath |
| Hebrew | Numbers 33:28 | 29 | 2/6 | Terah to Mithkah | Mithkah to Hashmonah |
| Hebrew | Deuteronomy 5:18 | 17 | 1/5 | adultery prohibited | murder prohibited |
| Hebrew | Deuteronomy 5:20 | 19 | 3/11 | false witness prohibited | theft prohibited |
| Hebrew | Deuteronomy 14:16 | 15 | 2/3 | little owl, great owl and barn owl | ostrich and nighthawk |
| Hebrew | Deuteronomy 14:17 | 18 | 1/4 | desert owl, vulture and cormorant | stork and heron |
| Hebrew | Deuteronomy 22:10 | 11 | 3/10 | ox and donkey yoked to plow | wool and linen worn together |
| Hebrew | Deuteronomy 25:12 | 13 | 2/13 | amputation and refusal of pity | unequal weights in a bag |
| Hebrew | Deuteronomy 28:17 | 16 | 1/7 | basket and kneading bowl | city and field |
| Hebrew | Deuteronomy 28:22 | 21 | 2/15 | list of diseases beginning with wasting disease | pestilence clings |
| Hebrew | Joshua 12:12 | 13 | 3/4 | Eglon and Gezer | Debir and Geder |
| Hebrew | Joshua 12:22 | 23 | 3/4 | Kedesh and Jokneam | Dor and the upland |
| Hebrew | Joshua 19:37 | 36 | 2/4 | Kedesh, Edrei and En-hazor | Adamah, Ramah and Hazor |
| Hebrew | Joshua 21:14 | 15 | 2/3 | Jattir and Eshtemoa | Holon and Debir |
| Hebrew | Judges 10:12 | 13 | 2/13 | Sidonians, Amalek and Maon | abandoning God for other gods |
| Hebrew | Ruth 4:19 | 20 | 3/5 | Hezron to Ram to Amminadab | Amminadab fathers Nahshon |
| Hebrew | 1 Samuel 8:14 | 13 | 3/13 | fields, vineyards and olive groves | daughters taken as perfumers |
| Hebrew | 1 Samuel 8:16 | 15 | 3/16 | servants and young men taken | a tithe on grain and vineyards |
| Hebrew | 2 Samuel 22:5 | 6 | 3/6 | breakers and torrents | ropes of Sheol and traps |
| Hebrew | 1 Chronicles 2:53 | 52 | 3/8 | clans of Kiriath-jearim | Shobal as father of Kiriath-jearim |
| Hebrew | 1 Chronicles 5:32 | 31 | 1/3 | Uzzi to Zerahiah to Meraioth | Abishua to Bukki to Uzzi |
| Hebrew | 1 Chronicles 6:11 | 10 | 3/7 | Zophai and Nahath | Amasai and Ahimoth |
| Hebrew | 1 Chronicles 7:30 | 31 | 2/8 | Asher, Beriah and their sister Serah | Beriah's sons |
| Hebrew | 1 Chronicles 7:34 | 35 | 4/2 | Shemer and Ahi | Helem and Zophah |
| Hebrew | 1 Chronicles 24:14 | 13 | 4/3 | fifteenth and sixteenth | thirteenth and fourteenth |
| Hebrew | 1 Chronicles 24:15 | 14 | 3/3 | seventeenth and eighteenth | fifteenth and sixteenth |
| Hebrew | 1 Chronicles 24:21 | 22 | 2/2 | Rehabiah and Isshiah | Shelomoth and Jahath |
| Hebrew | Ezra 2:43 | 44 | 3/3 | Ziha and Hasupha | Keros and Siaha |
| Hebrew | Nehemiah 7:46 | 47 | 3/3 | Ziha and Hasupha | Keros and Sia |
| Hebrew | Esther 9:9 | 10 | 1/0 | Parmashta through Vaizatha | summary of Haman's ten sons |
| Hebrew | Job 3:22 | 21 | 3/11 | rejoicing on finding a grave | waiting and searching for death |
| Hebrew | Job 3:23 | 22 | 2/10 | path hidden and man hedged in | rejoicing over a grave |
| Hebrew | Job 5:2 | 1 | 2/8 | resentment and envy kill | calling out for an answer |
| Hebrew | Job 5:18 | 19 | 3/10 | causing pain, binding up and healing | deliverance from six or seven distresses |
| Hebrew | Job 8:14 | 15 | 2/8 | confidence likened to a spider's house | leaning on a house that fails |
| Hebrew | Job 9:17 | 16 | 2/10 | storm and wounds without cause | calling and receiving an answer |
| Hebrew | Job 10:16 | 15 | 2/15 | lion hunting | wickedness, innocence and raised head |
| Hebrew | Job 10:22 | 21 | 3/14 | disorder and gloom in the land | departure to the land of darkness |
| Hebrew | Job 11:17 | 18 | 2/12 | noonday and morning | hope, confidence and lying down |
| Hebrew | Job 12:6 | 7 | 3/16 | plunderers' tents | instruction from the beasts |
| Hebrew | Job 13:26 | 25 | 2/12 | written accusations and sins of youth | a windblown leaf and dry straw |
| Hebrew | Job 15:3 | 4 | 3/12 | useless words of argument | reverence and meditation diminished |
| Hebrew | Job 15:32 | 31 | 2/10 | premature end and withered frond | trust in futility |
| Hebrew | Job 18:20 | 19 | 2/12 | reaction of west and east | absence of descendants |
| Hebrew | Job 19:4 | 5 | 2/9 | my error remains with me | opponents exalting themselves |
| Hebrew | Job 19:6 | 5 | 3/11 | God draws a net around the speaker | opponents making their case |
| Hebrew | Job 20:14 | 13 | 2/8 | food turned to cobra venom in stomach | keeping the morsel in one's mouth |
| Hebrew | Job 20:15 | 16 | 3/15 | swallowed wealth vomited up | viper's tongue |
| Hebrew | Job 20:18 | 17 | 2/12 | returning one's earnings | streams of honey and cream |
| Hebrew | Job 22:2 | 3 | 3/10 | benefit a man can bring to God | whether righteousness delights the Almighty |
| Hebrew | Job 22:6 | 5 | 3/10 | pledges taken and garments stripped | great wickedness and endless wrongdoing |
| Hebrew | Job 26:4 | 5 | 3/10 | speaker's words and breath | shades beneath the waters |
| Hebrew | Job 28:16 | 15 | 3/9 | gold of Ophir, onyx and sapphire | gold and silver as payment |
| Hebrew | Job 29:19 | 20 | 2/11 | roots, water and dew on a branch | fresh glory and bow in hand |
| Hebrew | Job 30:15 | 16 | 1/16 | terrors chase like the wind | soul poured out |
| Hebrew | Job 31:38 | 39 | 2/13 | ground cries and furrows weep | taking produce without payment |
| Hebrew | Job 34:3 | 2 | 3/8 | ear tests words as palate tastes food | appeal to wise listeners |
| Hebrew | Job 37:9 | 10 | 3/7 | storm out of its chamber | divine breath makes ice |
| Hebrew | Job 37:16 | 15 | 3/9 | balancing of clouds | divine charge and light of cloud |
| Hebrew | Job 38:32 | 33 | 3/12 | Mazzaroth and the Bear | statutes of the heavens |
| Hebrew | Job 38:40 | 39 | 3/6 | crouching in dens and ambush | hunting prey for lions |
| Hebrew | Job 39:2 | 1 | 2/12 | counting months of gestation | rock goats and deer giving birth |
| Hebrew | Job 39:6 | 5 | 2/11 | arid plain and salt land as home | wild donkey set free |
| Hebrew | Job 40:7 | 6 | 1/13 | gird your loins and answer | speaker introduced from the storm |
| Hebrew | Psalms 16:7 | 8 | 3/13 | counsel and nighttime admonition | the Lord continually before the speaker |
| Hebrew | Psalms 18:5 | 6 | 2/7 | ropes of death and torrents | ropes of Sheol and traps |
| Hebrew | Psalms 18:13 | 14 | 3/12 | radiance and passing clouds | thunder and divine voice |
| Hebrew | Psalms 21:4 | 3 | 3/13 | blessing and crown on head | desire of heart and request of lips |
| Hebrew | Psalms 25:4 | 5 | 2/7 | make known and teach the paths | walk in truth |
| Hebrew | Psalms 25:14 | 13 | 1/14 | secret counsel and covenant | posterity inherits land |
| Hebrew | Psalms 26:2 | 1 | 1/9 | examination of innermost parts and heart | appeal for judgment of integrity |
| Hebrew | Psalms 29:4 | 3 | 3/5 | voice with power and splendor | voice over the waters |
| Hebrew | Psalms 38:23 | 22 | 1/4 | hasten to help | do not abandon or remain distant |
| Hebrew | Psalms 40:14 | 13 | 1/7 | hurry to rescue | calamities beyond counting |
| Hebrew | Psalms 44:8 | 7 | 1/12 | enemies saved from and shamed | bow and sword cannot save |
| Hebrew | Psalms 44:26 | 25 | 3/9 | soul in dust and belly on ground | hidden face and forgotten affliction |
| Hebrew | Psalms 45:15 | 14 | 3/12 | embroidery and virgin companions | king's daughter within |
| Hebrew | Psalms 49:19 | 20 | 3/11 | self-blessing and human praise | going to the forebears |
| Hebrew | Psalms 50:8 | 9 | 3/13 | rebuke and continual offerings | bull and goats need not be taken |
| Hebrew | Psalms 51:4 | 3 | 1/7 | wash and cleanse sin | grace and abundant mercy |
| Hebrew | Psalms 55:9 | 10 | 1/10 | escape from storm | divide their speech |
| Hebrew | Psalms 69:15 | 16 | 2/14 | mud, sinking and deep water | torrent and swallowing depths |
| Hebrew | Psalms 69:30 | 31 | 3/15 | poor and in pain | song and thanksgiving |
| Hebrew | Psalms 73:20 | 21 | 2/10 | dream on waking | embittered heart |
| Hebrew | Psalms 73:21 | 22 | 2/9 | embittered heart and pierced insides | senseless like a beast |
| Hebrew | Psalms 75:6 | 5 | 2/10 | horn raised high and defiant neck | address to the boastful |
| Hebrew | Psalms 77:12 | 13 | 2/9 | remembering ancient wonders | meditating on divine works |
| Hebrew | Psalms 78:34 | 35 | 3/12 | seeking God after deaths | remembering God as rock |
| Hebrew | Psalms 89:52 | 51 | 3/9 | taunts against the anointed one's footsteps | petition to remember servants' reproach |
| Hebrew | Psalms 90:5 | 6 | 3/12 | torrent, sleep and morning grass | morning growth and evening withering |
| Hebrew | Psalms 90:7 | 8 | 1/9 | anger and terror | iniquities set before God |
| Hebrew | Psalms 92:4 | 5 | 3/6 | ten strings and harp | joy in God's works |
| Hebrew | Psalms 94:12 | 11 | 3/10 | blessing of the man taught and disciplined | the Lord knows human thoughts |
| Hebrew | Psalms 94:17 | 18 | 3/12 | soul nearly dwelling in silence | foot slipping and love supporting |
| Hebrew | Psalms 98:5 | 6 | 2/6 | lyre and voice of song | trumpets and ram's horn |
| Hebrew | Psalms 104:29 | 30 | 2/13 | withdrawn breath and return to dust | sent Spirit and renewed ground |
| Hebrew | Psalms 106:4 | 5 | 2/8 | petition to remember and visit | purpose of seeing the chosen ones' welfare |
| Hebrew | Psalms 106:5 | 4 | 2/15 | seeing the chosen ones and sharing joy | petition to remember and visit |
| Hebrew | Psalms 106:33 | 34 | 2/9 | rebellion and rash speech | failure to destroy the peoples |
| Hebrew | Psalms 109:7 | 6 | 3/13 | guilty verdict and prayer becoming sin | accuser stands on his right |
| Hebrew | Psalms 109:10 | 9 | 1/11 | children wandering and begging | orphans and widow |
| Hebrew | Psalms 118:18 | 17 | 1/10 | chastened but spared death | declaration of life and recounting deeds |
| Hebrew | Psalms 119:7 | 8 | 2/12 | thanks with upright heart | keeping statutes and plea against abandonment |
| Hebrew | Psalms 119:33 | 32 | 2/10 | instruction in statutes | running the path of commandments |
| Hebrew | Psalms 119:41 | 42 | 2/11 | loyal love and salvation to come | answer for the one reproaching |
| Hebrew | Psalms 119:70 | 69 | 2/13 | heart thick as fat | smeared with lies |
| Hebrew | Psalms 119:74 | 75 | 2/13 | those who fear see and rejoice | knowledge that judgments are righteous |
| Hebrew | Psalms 119:100 | 99 | 1/8 | understanding beyond the aged | insight beyond teachers |
| Hebrew | Psalms 119:103 | 102 | 2/12 | words sweeter than honey | refusal to turn aside from judgments |
| Hebrew | Psalms 119:127 | 128 | 3/9 | commandments valued above gold | precepts and rejection of false paths |
| Hebrew | Psalms 119:150 | 151 | 3/14 | schemers near, law far | Lord near, commands true |
| Hebrew | Psalms 119:156 | 157 | 2/9 | many mercies | many pursuers |
| Hebrew | Psalms 119:169 | 168 | 3/12 | cry draws near and asks understanding | precepts and testimonies kept |
| Hebrew | Psalms 125:4 | 3 | 1/6 | doing good to the upright | scepter of wickedness |
| Hebrew | Psalms 139:2 | 1 | 3/9 | sitting, rising and thought from afar | superscription and divine searching |
| Hebrew | Psalms 139:18 | 17 | 1/15 | counting more than sand | preciousness of God's thoughts |
| Hebrew | Psalms 139:20 | 21 | 3/9 | enemies' malicious speech | hatred of those who hate the Lord |
| Hebrew | Psalms 143:9 | 10 | 2/10 | rescue and hiding | instruction to do God's will |
| Hebrew | Psalms 144:13 | 12 | 2/15 | storehouses and teeming flocks | sons likened to saplings |
| Hebrew | Psalms 145:10 | 9 | 3/8 | works give thanks and faithful bless | goodness and compassion over works |
| Hebrew | Psalms 145:14 | 13 | 3/8 | supporting the falling and straightening the bent | everlasting kingdom |
| Hebrew | Psalms 147:11 | 12 | 1/11 | pleasure in those who fear and wait | Jerusalem and Zion summoned to praise |
| Hebrew | Proverbs 2:22 | 21 | 2/12 | wicked cut off from land | upright dwell in it |
| Hebrew | Proverbs 4:8 | 9 | 1/8 | embracing wisdom and receiving honor | wreath and crown |
| Hebrew | Proverbs 6:6 | 5 | 3/7 | ant and sluggard | gazelle and bird escaping |
| Hebrew | Proverbs 18:24 | 23 | 3/15 | companions and a devoted friend | poor man's plea and rich man's reply |
| Hebrew | Proverbs 19:9 | 10 | 3/12 | false witness and lies | luxury unsuitable for a fool |
| Hebrew | Proverbs 19:26 | 27 | 3/13 | wrongdoing against father and mother | son told about heeding instruction |
| Hebrew | Proverbs 21:16 | 17 | 3/10 | wandering into the assembly of the dead | pleasure leading to want |
| Hebrew | Proverbs 23:4 | 3 | 2/10 | toil to become rich | craving deceptive delicacies |
| Hebrew | Proverbs 23:28 | 27 | 2/10 | ambush like a bandit | prostitute likened to a pit |
| Hebrew | Proverbs 24:2 | 1 | 3/7 | plotting violence and speaking trouble | warning against envying evil people |
| Hebrew | Proverbs 24:11 | 10 | 2/9 | rescuing those taken to death | faltering in distress |
| Hebrew | Proverbs 26:11 | 10 | 3/11 | dog returning to vomit | archer and hiring |
| Hebrew | Proverbs 26:20 | 21 | 3/11 | fire dies without wood | charcoal kindles coals |
| Hebrew | Proverbs 29:25 | 26 | 3/13 | fear as a snare | seeking a ruler's favor |
| Hebrew | Proverbs 30:28 | 27 | 2/11 | lizard in royal palaces | locusts marching without a king |
| Hebrew | Proverbs 31:28 | 29 | 2/10 | children bless her and husband praises her | his words about valiant daughters |
| Hebrew | Ecclesiastes 1:15 | 14 | 2/9 | bent thing and missing thing | deeds under heaven |
| Hebrew | Ecclesiastes 3:2 | 3 | 2/12 | birth, death, planting and uprooting | killing, healing and breaking down |
| Hebrew | Song of Songs 5:3 | 4 | 2/15 | tunic removed and feet washed | beloved's hand at opening |
| Hebrew | Song of Songs 5:7 | 8 | 3/15 | watchmen strike and wound | oath to Jerusalem's daughters |
| Hebrew | Song of Songs 7:1 | 2 | 2/13 | repeated call to the Shulammite | sandaled feet |
| Hebrew | Lamentations 3:25 | 26 | 3/9 | Lord good to the waiting soul | silent waiting for deliverance |
| Hebrew | Lamentations 3:27 | 26 | 3/9 | yoke borne in youth | silent waiting for deliverance |
| Hebrew | Lamentations 3:32 | 31 | 3/13 | grief followed by compassion | no rejection forever |
| Hebrew | Lamentations 3:40 | 41 | 2/8 | searching ways and returning | lifting heart and hands |
| Hebrew | Lamentations 3:41 | 42 | 3/11 | lifting heart and hands | confession of rebellion |
| Hebrew | Lamentations 3:59 | 58 | 2/9 | see my wrong and judge my cause | pleading the cause and redeeming life |
| Hebrew | Lamentations 5:14 | 13 | 1/9 | elders at gate and music ceasing | young men carrying a mill |
| Hebrew | Isaiah 4:6 | 5 | 3/16 | shelter from heat and rain | creation over Zion |
| Hebrew | Isaiah 32:11 | 12 | 1/13 | trembling, stripping and girding | beating breasts in mourning |
| Hebrew | Isaiah 33:4 | 5 | 3/12 | spoil gathered like insects | exalted Lord fills Zion |
| Hebrew | Isaiah 33:11 | 12 | 1/13 | conceiving dry grass and bearing stubble | peoples burnt like lime |
| Hebrew | Isaiah 49:19 | 20 | 3/20 | waste places now crowded | bereaved children say space is tight |
| Hebrew | Isaiah 54:12 | 13 | 3/9 | pinnacles and gates of gems | children taught by the Lord |
| Hebrew | Isaiah 57:20 | 21 | 3/15 | restless sea casting mud | divine declaration of no peace |
| Hebrew | Jeremiah 50:11 | 10 | 2/10 | rejoicing pillagers addressed | Chaldea becoming plunder |
| Hebrew | Jeremiah 50:36 | 35 | 3/13 | sword against diviners and warriors | sword against the Chaldeans |
| Hebrew | Ezekiel 16:21 | 20 | 3/12 | slaughter of God's children | taking sons and daughters |
| Hebrew | Ezekiel 16:24 | 23 | 2/11 | raised platform built in every square | double cry of woe |
| Hebrew | Ezekiel 16:55 | 56 | 3/12 | restoration of Sodom and Samaria | Sodom as a byword |
| Hebrew | Ezekiel 34:4 | 3 | 3/19 | weak and sick neglected | fat consumed and wool worn |
| Hebrew | Ezekiel 42:5 | 6 | 2/15 | galleries reduce upper rooms | three stories without pillars |
| Hebrew | Daniel 2:7 | 8 | 3/14 | second request for the king's dream | the king answers |
| Hebrew | Daniel 2:40 | 39 | 3/20 | fourth kingdom like iron | succeeding inferior kingdom |
| Hebrew | Daniel 2:42 | 41 | 1/12 | toes and partly strong, partly fragile kingdom | feet and toes, kingdom divided |
| Hebrew | Daniel 3:9 | 10 | 3/8 | salutation to Nebuchadnezzar | reminder of his decree |
| Hebrew | Daniel 4:18 | 17 | 3/17 | lovely foliage and abundant fruit | tree grows tall and strong |
| Hebrew | Daniel 5:29 | 30 | 3/22 | Belshazzar orders Daniel clothed in purple | Belshazzar killed that night |
| Hebrew | Daniel 7:12 | 11 | 2/14 | remaining beasts lose dominion | vision of boastful speech and the beast |
| Hebrew | Daniel 7:25 | 24 | 2/23 | words against the Most High and wearing down holy ones | ten horns interpreted |
| Hebrew | Daniel 7:26 | 25 | 1/12 | court sits and dominion removed | words against the Most High |
| Hebrew | Daniel 11:43 | 42 | 3/18 | hidden gold and silver of Egypt | stretching the hand over countries |
| Hebrew | Hosea 2:7 | 6 | 2/23 | mother's lovers and provisions | compassion withheld from the children |
| Hebrew | Hosea 4:2 | 3 | 1/9 | catalogue of offenses and bloodshed | mourning land |
| Hebrew | Joel 4:5 | 4 | 1/11 | silver, gold and treasures taken | Tyre and Sidon addressed |
| Hebrew | Micah 6:11 | 10 | 3/10 | wicked scales and deceptive weights | treasures in the wicked house and a short measure |
| Latin | Genesis 38:4 | 3 | 3/10 | second birth, Onan | birth of Er |
| Latin | Numbers 26:31 | 32 | 3/6 | Asriel and Shechem | Shemida |
| Latin | Numbers 33:19 | 18 | 3/8 | Rithmah to Rimmon-perez | Hazeroth to Rithmah |
| Latin | Deuteronomy 14:16 | 17 | 1/0 | heron, swan and ibis | cormorant and swamphen |
| Latin | Deuteronomy 28:6 | 5 | 3/7 | blessing in coming and going | blessing of granaries |
| Latin | Joshua 12:14 | 13 | 2/4 | Hormah and Arad | Debir and Geder |
| Latin | Joshua 12:15 | 16 | 2/4 | Libnah and Adullam | Makkedah and Bethel |
| Latin | 1 Samuel 2:6 | 7 | 3/11 | death, life and the underworld | poverty, riches and humility |
| Latin | 1 Chronicles 6:6 | 5 | 1/3 | Uzzi to Zerahiah to Meraioth | Abishua to Bukki to Uzzi |
| Latin | 1 Chronicles 6:36 | 35 | 3/5 | Elkanah, Joel and Azariah | Zuph followed by Elkanah |
| Latin | 1 Chronicles 24:16 | 17 | 1/3 | nineteenth and twentieth courses | twenty-first and twenty-second courses |
| Latin | Ezra 2:49 | 50 | 1/3 | Uzza, Paseah and Besai | Asnah and Meunim |
| Latin | Nehemiah 7:51 | 52 | 1/2 | Gazzam, Uzza and Paseah | Besai and Meunim |
| Latin | 2 Maccabees 2:32 | 33 | 2/9 | brevity and avoidance of detail | formal beginning of the narrative |
| Latin | 2 Maccabees 11:32 | 33 | 3/5 | Menelaus sent to speak | farewell and date |
| Latin | Job 39:3 | 2 | 1/10 | crouching, birth and groans | counting months of gestation |
| Latin | Job 39:13 | 12 | 3/3 | ostrich, heron and hawk | trusting an animal with seed |
| Latin | Psalms 101:21 | 22 | 3/7 | hearing prisoners and releasing children | proclamation in Zion |
| Latin | Ecclesiastes 3:2 | 3 | 3/12 | birth and planting | killing and healing |
| Latin | Ecclesiastes 3:3 | 4 | 1/7 | killing, healing and destroying | weeping and laughing |
| Latin | Ecclesiastes 3:7 | 6 | 1/7 | tearing, sewing and keeping silent | acquiring and losing |
| Latin | Wisdom of Solomon 4:13 | 12 | 2/6 | short span and many years fulfilled | frivolity obscures good |
| Latin | Sirach 25:20 | 21 | 2/7 | affliction associated with haters | vengeance associated with enemies |
| Latin | Sirach 47:18 | 17 | 2/4 | songs and proverbs admired by the lands | riddles and comparisons |
| Latin | 1 Thessalonians 5:16 | 15 | 2/4 | continual rejoicing | repayment of evil prohibited |
