# Manchester United: wider search beyond the top five leagues

As of 20 December 2026. The target grid (`03_targets.md`) only sees the five big leagues. Brighton buy much of their squad elsewhere, so this stage looks at the leagues the free data can reach, with less detail and more uncertainty. Every score here is an **estimate**: treat it as a reason to watch a player, not a verdict.

![Estimated role score with error range, best players per role](figures/05_wider_search.png)

## What it found

- **Coverage.** 735 players with 900+ minutes in the Eredivisie, Liga Portugal and Süper Lig (Sofascore, season to 20 April 2026): Süper Lig 253, Eredivisie 244, Liga Portugal 238. 99% linked to Transfermarkt (age, value, contract) and 61% to an FC 27 card (position, current club). Nine more leagues have only minutes, goals and assists (Transfermarkt).
- **League strength.** Attacking output shrinks when players move up: per 90, a goal or assist in the Süper Lig is worth 0.81, the Liga Portugal is worth 0.75, the Belgian Pro League is worth 0.71, the Ukrainian Premier League is worth 0.67, the Russian Premier League is worth 0.67, the Eredivisie is worth 0.64, the Scottish Premiership is worth 0.64, the Danish Superliga is worth 0.61, the Greek Super League is worth 0.57 of one in the top five (attackers and midfielders who moved, relative to moves between top-5 leagues). Every attacking number from those leagues is discounted by this factor before scoring.
- **What the light data can estimate.** A role is estimated only if the light metrics explain at least 50% of the full role score for top-5 players (cross-validated). Of the 5 briefed roles, 2 pass (attacking wingback R² 0.80, wingback R² 0.72). The others depend on passing, aerial or goalkeeping numbers the light data does not have; centre-backs are ranked on the closest role it can estimate, goalkeepers only on the watch list.
- **LCB (defender).** Clear the horizon rules on the central estimate: Chibuike Nwaiwu (Trabzonspor, €10m), Otavio (CF Estrela Amadora, €2m). Ranked as stopper (stand-in).
- **RB (wingback).** Clear the horizon rules on the central estimate: Giorgos Vagiannidis (Sporting CP, €8m), Bart van Rooij (FC Twente, €10m), Mithat Pala (Caykur Rizespor, €3m), Sidny Lopes Cabral (Trabzonspor, €4m).
- **RCB (ball playing defender).** Clear the horizon rules on the central estimate: Chibuike Nwaiwu (Trabzonspor, €10m), Otavio (CF Estrela Amadora, €2m). Ranked as stopper (stand-in).
- **LB (attacking wingback).** Nobody clears the horizon rules on the central estimate; the best are listed below with their range.
- **Brighton check, wider.** Of 35 paid Brighton signings (2021-2025), 6 played 900+ minutes in a top-5 league the season before; the wider leagues add 9 more (Simon Adingra, Bart Verbruggen, Ibrahim Osman, Yankuba Minteh, Mats Wieffer, Ferdi Kadıoğlu, Matt O'Riley, Charalampos Kostoulas, Maxim De Cuyper), all through Transfermarkt's goals and assists (the Sofascore file covers only 2025-26). On those numbers alone, 3 would have stood out, in the top quarter of top-5 players in their position group after the league discount (Mats Wieffer 79th, Matt O'Riley 90th, Maxim De Cuyper 85th). 17 came from leagues none of the free data covers (the Championship, Scandinavia outside Denmark, South America, Japan, Czechia ...), including Georginio Rutter, João Pedro, Diego Gómez.

## League factors

Based on 680 moves between top-5 leagues (G+A per 90 kept 0.95 after the move) and the moves below; 90% interval from resampling players.

| League | Movers to the top five | Seasons | Factor (90% interval) |
|---|---|---|---|
| Süper Lig | 58 | 2012-2025 | 0.81 (0.72–0.92) |
| Liga Portugal | 84 | 2012-2025 | 0.75 (0.68–0.83) |
| Belgian Pro League | 96 | 2012-2025 | 0.71 (0.64–0.80) |
| Ukrainian Premier League | 24 | 2012-2025 | 0.67 (0.58–0.78) |
| Russian Premier League | 25 | 2012-2023 | 0.67 (0.55–0.84) |
| Eredivisie | 86 | 2012-2025 | 0.64 (0.57–0.71) |
| Scottish Premiership | 17 | 2012-2025 | 0.64 (0.51–0.75) |
| Danish Superliga | 26 | 2012-2025 | 0.61 (0.52–0.71) |
| Greek Super League | 20 | 2012-2025 | 0.57 (0.44–0.74) |

## Light role models

Ridge regression of the full role score on percentiles of nine light metrics (xG, xA, shots, shots on target, goals, assists, tackles, interceptions per 90, share of starts), trained on top-5 players who appear in both data sets. The Sofascore rating is left out: it is not comparable across leagues.

| Role | Training players | Cross-validated R² | Error (score points) | Used |
|---|---|---|---|---|
| attacking wingback | 429 | 0.80 | ±11 | yes |
| ball playing defender | 411 | 0.22 | ±14 | no |
| ball playing keeper | 112 | -0.10 | ±18 | no |
| defender | 411 | 0.35 | ±11 | no |
| stopper | 411 | 0.62 | ±8 | yes |
| wingback | 429 | 0.72 | ±11 | yes |

17 of 28 roles pass overall; attacking and wide roles do best (shadow striker, inside forward R² above 0.8).

## LCB: defender (minimum ★★★½☆)

Ranked as **stopper** (stand-in: the closest role the light data can estimate); error ±8 score points. 155 players fit the slot. Top 5 per horizon by estimated score (long term: estimated potential). *Meets bar*: the horizon's rule holds on the central estimate (yes), only at the top of the range (within error), or not (no).

**Long term**

| Player | Club now | 2025-26 league | Age | Value | Est. score | Stars now (range) | Potential | Meets bar | xG+xA /90 (adj.) | Tackles+int /90 |
|---|---|---|---|---|---|---|---|---|---|---|
| Otavio | CF Estrela Amadora | Liga Portugal | 21 | €2m | 68 ± 8 | ★★★½☆ (3.5–4) | ★★★★½ | no | 0.03 | 5.1 |
| Marvin Young | Sparta Rotterdam | Eredivisie | 21 | €5m | 61 ± 8 | ★★★½☆ (3–4) | ★★★★☆ | no | 0.03 | 3.4 |
| Henrique Silva | CD Santa Clara | Liga Portugal | 21 | €500k | 56 ± 8 | ★★★½☆ (3–3.5) | ★★★½☆ | no | 0.03 | 3.0 |
| Bastien Meupiyou | FC Alverca | Liga Portugal | 20 | €7m | 53 ± 8 | ★★★☆☆ (2.5–3.5) | ★★★½☆ | no | 0.04 | 2.7 |
| Juan Rodríguez | Cagliari Calcio | Liga Portugal | 20 | €1m | 50 ± 8 | ★★★☆☆ (2–3.5) | ★★★½☆ | no | 0.05 | 2.8 |

**Medium term**

| Player | Club now | 2025-26 league | Age | Value | Est. score | Stars now (range) | Potential | Meets bar | xG+xA /90 (adj.) | Tackles+int /90 |
|---|---|---|---|---|---|---|---|---|---|---|
| Chibuike Nwaiwu | Trabzonspor | Süper Lig | 23 | €10m | 72 ± 8 | ★★★★☆ (3.5–5) | ★★★★½ | yes | 0.14 | 4.2 |
| Kaiky Naves | Sociedade Esportiva Palmeiras | Liga Portugal | 24 | €4m | 70 ± 8 | ★★★★☆ (3.5–5) | ★★★★☆ | no | 0.06 | 4.0 |
| Ze Vitor | CD Nacional | Liga Portugal | 25 | €2m | 70 ± 8 | ★★★★☆ (3.5–4.5) | ★★★★☆ | no | 0.09 | 3.6 |
| Otavio | CF Estrela Amadora | Liga Portugal | 21 | €2m | 68 ± 8 | ★★★½☆ (3.5–4) | ★★★★½ | yes | 0.03 | 5.1 |
| Justin Hubner | Fortuna Sittardia Combinatie | Eredivisie | 23 | €1m | 64 ± 8 | ★★★½☆ (3–4) | ★★★½☆ | within error | 0.13 | 3.4 |

**Watch list, basic data only** (other leagues, 1500+ minutes in 2025-26, age window of the brief, by market value; no performance score)

| Player | Club | League | Age | Minutes | G+A /90 (adj.) | Value | Contract |
|---|---|---|---|---|---|---|---|
| Joel Ordóñez | Club Brugge KV | Belgian Pro League | 22 | 1822 | 0.11 | €33m | Jun 2029 |
| Emmanuel Fernandez | Rangers FC | Scottish Premiership | 25 | 1817 | 0.16 | €18m | Jun 2029 |
| Matte Smets | KRC Genk | Belgian Pro League | 22 | 2700 | 0.02 | €10m | Jun 2030 |
| Taras Mykhavko | Dynamo Kyiv | Ukrainian Premier League | 21 | 1903 | 0.16 | €10m | Dec 2030 |
| Zeno Van Den Bosch | Royal Antwerp FC | Belgian Pro League | 23 | 2470 | 0.00 | €6m | – |
| Ruslan Litvinov | FK Spartak Moskva | Russian Premier League | 25 | 2085 | 0.14 | €6m | Jun 2029 |
| Nicolás Marichal | FK Dinamo Moskva | Russian Premier League | 25 | 1906 | 0.19 | €6m | Jun 2029 |
| Nasser Djiga | Rangers FC | Scottish Premiership | 24 | 1554 | 0.00 | €6m | Jun 2030 |

## GK: ball playing keeper (minimum ★★★☆☆)

No light model for this role: see the watch list.
**Watch list, basic data only** (other leagues, 1500+ minutes in 2025-26, age window of the brief, by market value; no performance score)

| Player | Club | League | Age | Minutes | G+A /90 (adj.) | Value | Contract |
|---|---|---|---|---|---|---|---|
| Konstantinos Tzolakis | Olympiakos Syndesmos Filathlon Peiraios | Greek Super League | 24 | 2340 | 0.00 | €18m | Jun 2027 |
| Stanislav Agkatsev | FK Krasnodar | Russian Premier League | 24 | 2700 | 0.00 | €12m | Jun 2029 |
| Dmytro Riznyk | FC Shakhtar Donetsk | Ukrainian Premier League | 27 | 2160 | 0.03 | €8m | Dec 2027 |
| Kjell Scherpen | Union Saint-Gilloise | Belgian Pro League | 26 | 1935 | 0.00 | €8m | Jun 2028 |
| Matthieu Epolo | Standard Liège | Belgian Pro League | 21 | 1890 | 0.00 | €8m | Jun 2029 |
| Leo Kokubo | Sint-Truidense VV | Belgian Pro League | 25 | 2700 | 0.00 | €5m | Jun 2027 |
| Tobe Leysen | Oud-Heverlee Leuven | Belgian Pro League | 24 | 2138 | 0.00 | €5m | Jun 2027 |
| Dominik Kotarski | FC Copenhagen | Danish Superliga | 26 | 1980 | 0.00 | €5m | Jun 2030 |

## RB: wingback (minimum ★★★½☆)

Ranked as **wingback**; error ±11 score points. 63 players fit the slot. Top 5 per horizon by estimated score (long term: estimated potential). *Meets bar*: the horizon's rule holds on the central estimate (yes), only at the top of the range (within error), or not (no).

**Short term (ready now)**

| Player | Club now | 2025-26 league | Age | Value | Est. score | Stars now (range) | Potential | Meets bar | xG+xA /90 (adj.) | Tackles+int /90 |
|---|---|---|---|---|---|---|---|---|---|---|
| Giorgos Vagiannidis | Sporting CP | Liga Portugal | 25 | €8m | 71 ± 11 | ★★★½☆ (3–4) | ★★★½☆ | yes | 0.22 | 2.9 |
| Bart van Rooij | FC Twente | Eredivisie | 25 | €10m | 71 ± 11 | ★★★½☆ (3–4) | ★★★½☆ | yes | 0.15 | 3.8 |
| Mithat Pala | Caykur Rizespor | Süper Lig | 26 | €3m | 68 ± 11 | ★★★½☆ (3–4) | ★★★½☆ | yes | 0.17 | 3.3 |
| Sidny Lopes Cabral | Trabzonspor | Liga Portugal | 24 | €4m | 67 ± 11 | ★★★½☆ (3–4) | ★★★½☆ | yes | 0.41 | 2.0 |
| Sergiño Dest | PSV | Eredivisie | 26 | €18m | 66 ± 11 | ★★★☆☆ (3–3.5) | ★★★½☆ | within error | 0.14 | 2.9 |

**Medium term**

| Player | Club now | 2025-26 league | Age | Value | Est. score | Stars now (range) | Potential | Meets bar | xG+xA /90 (adj.) | Tackles+int /90 |
|---|---|---|---|---|---|---|---|---|---|---|
| Giorgos Vagiannidis | Sporting CP | Liga Portugal | 25 | €8m | 71 ± 11 | ★★★½☆ (3–4) | ★★★½☆ | no | 0.22 | 2.9 |
| Bart van Rooij | FC Twente | Eredivisie | 25 | €10m | 71 ± 11 | ★★★½☆ (3–4) | ★★★½☆ | no | 0.15 | 3.8 |
| Alberto Costa | FC Porto | Liga Portugal | 23 | €18m | 68 ± 11 | ★★★½☆ (3–4) | ★★★½☆ | within error | 0.16 | 3.7 |
| Sidny Lopes Cabral | Trabzonspor | Liga Portugal | 24 | €4m | 67 ± 11 | ★★★½☆ (3–4) | ★★★½☆ | no | 0.41 | 2.0 |
| Kiliann Sildillia | PSV | Eredivisie | 24 | €7m | 65 ± 11 | ★★★☆☆ (2.5–3.5) | ★★★½☆ | no | 0.24 | 2.8 |

**Watch list, basic data only** (other leagues, 1500+ minutes in 2025-26, age window of the brief, by market value; no performance score)

| Player | Club | League | Age | Minutes | G+A /90 (adj.) | Value | Contract |
|---|---|---|---|---|---|---|---|
| Zakaria El Ouahdi | KRC Genk | Belgian Pro League | 24 | 2105 | 0.28 | €17m | Jun 2028 |
| Aleksandr Silyanov | Футбольный клуб "Локомотив" Москва | Russian Premier League | 25 | 2357 | 0.10 | €8m | Jun 2029 |
| Kyriani Sabbe | Club Brugge KV | Belgian Pro League | 21 | 1510 | 0.21 | €8m | Jun 2028 |
| Juan José Cáceres | FK Dinamo Moskva | Russian Premier League | 26 | 2064 | 0.23 | €5m | Dec 2029 |
| Gustavo Mantuan | AO FK Zenit Sankt-Peterburg | Russian Premier League | 25 | 1933 | 0.16 | €5m | Jun 2030 |
| Lazaros Rota | Athlitiki Enosi Konstantinoupoleos | Greek Super League | 29 | 2057 | 0.12 | €4m | Jun 2030 |
| Davide Calabria | Panathinaikos Athlitikos Omilos | Greek Super League | 30 | 1581 | 0.20 | €4m | Jun 2028 |
| Thérence Koudou | KV Mechelen | Belgian Pro League | 22 | 2229 | 0.14 | €4m | Jun 2029 |

## RCB: ball playing defender (minimum ★★★½☆)

Ranked as **stopper** (stand-in: the closest role the light data can estimate); error ±8 score points. 155 players fit the slot. Top 5 per horizon by estimated score (long term: estimated potential). *Meets bar*: the horizon's rule holds on the central estimate (yes), only at the top of the range (within error), or not (no).

**Long term**

| Player | Club now | 2025-26 league | Age | Value | Est. score | Stars now (range) | Potential | Meets bar | xG+xA /90 (adj.) | Tackles+int /90 |
|---|---|---|---|---|---|---|---|---|---|---|
| Otavio | CF Estrela Amadora | Liga Portugal | 21 | €2m | 68 ± 8 | ★★★½☆ (3.5–4) | ★★★★½ | no | 0.03 | 5.1 |
| Marvin Young | Sparta Rotterdam | Eredivisie | 21 | €5m | 61 ± 8 | ★★★½☆ (3–4) | ★★★★☆ | no | 0.03 | 3.4 |
| Henrique Silva | CD Santa Clara | Liga Portugal | 21 | €500k | 56 ± 8 | ★★★½☆ (3–3.5) | ★★★½☆ | no | 0.03 | 3.0 |
| Bastien Meupiyou | FC Alverca | Liga Portugal | 20 | €7m | 53 ± 8 | ★★★☆☆ (2.5–3.5) | ★★★½☆ | no | 0.04 | 2.7 |
| Juan Rodríguez | Cagliari Calcio | Liga Portugal | 20 | €1m | 50 ± 8 | ★★★☆☆ (2–3.5) | ★★★½☆ | no | 0.05 | 2.8 |

**Medium term**

| Player | Club now | 2025-26 league | Age | Value | Est. score | Stars now (range) | Potential | Meets bar | xG+xA /90 (adj.) | Tackles+int /90 |
|---|---|---|---|---|---|---|---|---|---|---|
| Chibuike Nwaiwu | Trabzonspor | Süper Lig | 23 | €10m | 72 ± 8 | ★★★★☆ (3.5–5) | ★★★★½ | yes | 0.14 | 4.2 |
| Kaiky Naves | Sociedade Esportiva Palmeiras | Liga Portugal | 24 | €4m | 70 ± 8 | ★★★★☆ (3.5–5) | ★★★★☆ | no | 0.06 | 4.0 |
| Ze Vitor | CD Nacional | Liga Portugal | 25 | €2m | 70 ± 8 | ★★★★☆ (3.5–4.5) | ★★★★☆ | no | 0.09 | 3.6 |
| Otavio | CF Estrela Amadora | Liga Portugal | 21 | €2m | 68 ± 8 | ★★★½☆ (3.5–4) | ★★★★½ | yes | 0.03 | 5.1 |
| Justin Hubner | Fortuna Sittardia Combinatie | Eredivisie | 23 | €1m | 64 ± 8 | ★★★½☆ (3–4) | ★★★½☆ | within error | 0.13 | 3.4 |

**Watch list, basic data only** (other leagues, 1500+ minutes in 2025-26, age window of the brief, by market value; no performance score)

| Player | Club | League | Age | Minutes | G+A /90 (adj.) | Value | Contract |
|---|---|---|---|---|---|---|---|
| Joel Ordóñez | Club Brugge KV | Belgian Pro League | 22 | 1822 | 0.11 | €33m | Jun 2029 |
| Emmanuel Fernandez | Rangers FC | Scottish Premiership | 25 | 1817 | 0.16 | €18m | Jun 2029 |
| Matte Smets | KRC Genk | Belgian Pro League | 22 | 2700 | 0.02 | €10m | Jun 2030 |
| Taras Mykhavko | Dynamo Kyiv | Ukrainian Premier League | 21 | 1903 | 0.16 | €10m | Dec 2030 |
| Zeno Van Den Bosch | Royal Antwerp FC | Belgian Pro League | 23 | 2470 | 0.00 | €6m | – |
| Ruslan Litvinov | FK Spartak Moskva | Russian Premier League | 25 | 2085 | 0.14 | €6m | Jun 2029 |
| Nicolás Marichal | FK Dinamo Moskva | Russian Premier League | 25 | 1906 | 0.19 | €6m | Jun 2029 |
| Nasser Djiga | Rangers FC | Scottish Premiership | 24 | 1554 | 0.00 | €6m | Jun 2030 |

## LB: attacking wingback (minimum ★★★★☆)

Ranked as **attacking wingback**; error ±11 score points. 50 players fit the slot. Top 5 per horizon by estimated score (long term: estimated potential). *Meets bar*: the horizon's rule holds on the central estimate (yes), only at the top of the range (within error), or not (no).

**Long term**

| Player | Club now | 2025-26 league | Age | Value | Est. score | Stars now (range) | Potential | Meets bar | xG+xA /90 (adj.) | Tackles+int /90 |
|---|---|---|---|---|---|---|---|---|---|---|
| Mats Rots | TSG Hoffenheim | Eredivisie | 20 | €12m | 58 ± 11 | ★★★☆☆ (2.5–3.5) | ★★★½☆ | no | 0.17 | 3.4 |
| Francisco Chissumba | FC Alverca | Liga Portugal | 21 | €5m | 25 ± 11 | ★½☆☆☆ (1.5–2) | ★★☆☆☆ | no | 0.08 | 3.1 |

**Medium term**

| Player | Club now | 2025-26 league | Age | Value | Est. score | Stars now (range) | Potential | Meets bar | xG+xA /90 (adj.) | Tackles+int /90 |
|---|---|---|---|---|---|---|---|---|---|---|
| Jordan Bos | Feyenoord | Eredivisie | 24 | €12m | 74 ± 11 | ★★★½☆ (3–4) | ★★★½☆ | no | 0.19 | 4.3 |
| Samuel Dahl | SL Benfica | Liga Portugal | 23 | €13m | 63 ± 11 | ★★★☆☆ (3–3.5) | ★★★½☆ | no | 0.13 | 3.4 |
| Archie Brown | Fenerbahce | Süper Lig | 24 | €12m | 63 ± 11 | ★★★☆☆ (3–3.5) | ★★★½☆ | no | 0.17 | 2.8 |
| Aske Adelgaard | Go Ahead Eagles | Eredivisie | 23 | €1m | 59 ± 11 | ★★★☆☆ (2.5–3.5) | ★★★½☆ | no | 0.10 | 3.3 |
| Mats Rots | TSG Hoffenheim | Eredivisie | 20 | €12m | 58 ± 11 | ★★★☆☆ (2.5–3.5) | ★★★½☆ | no | 0.17 | 3.4 |

**Watch list, basic data only** (other leagues, 1500+ minutes in 2025-26, age window of the brief, by market value; no performance score)

| Player | Club | League | Age | Minutes | G+A /90 (adj.) | Value | Contract |
|---|---|---|---|---|---|---|---|
| Joaquin Seys | Club Brugge KV | Belgian Pro League | 21 | 2115 | 0.12 | €20m | Jun 2029 |
| Pedro Henrique | FC Shakhtar Donetsk | Ukrainian Premier League | 24 | 1881 | 0.16 | €8m | Dec 2030 |
| Rubens | FK Dinamo Moskva | Russian Premier League | 25 | 1547 | 0.00 | €8m | Jun 2030 |
| Nazinho | Cercle Brugge | Belgian Pro League | 23 | 2074 | 0.22 | €6m | Jun 2030 |
| Ilya Rozhkov | FC Rubin Kazan | Russian Premier League | 21 | 2165 | 0.06 | €5m | Jun 2028 |
| Victor Bak | FC Midtjylland | Danish Superliga | 23 | 1604 | 0.10 | €4m | Jun 2030 |
| Taiga Hata | Sint-Truidense VV | Belgian Pro League | 24 | 2014 | 0.13 | €2m | Jun 2028 |
| Nikolas Dyhr | Randers FC | Danish Superliga | 25 | 1911 | 0.09 | €2m | Jun 2028 |

## Brighton check, wider

Which data would have shown each paid signing's season before the move? For the wider leagues: his goals and assists per 90, discounted by the league factor, as a percentile of top-5 players in the same Transfermarkt position group that season.

| Date | Player | From | Fee | Season before | League | Minutes | Coverage | G+A /90 adj. (pct vs top 5) |
|---|---|---|---|---|---|---|---|---|
| 2021-07-16 | Kjell Scherpen | Ajax | €5m | 2020-21 | Eredivisie | 180 | under 900 minutes | – |
| 2021-08-10 | Kaoru Mitoma | Kawasaki Front. | €3m | 2020-21 | not in the data | – | league not in the data | – |
| 2021-08-31 | Marc Cucurella | Getafe | €18m | 2020-21 | LaLiga | 3249 | top-5 data | – |
| 2021-08-31 | Abdallah Sima | Slavia Praha | €8m | 2020-21 | not in the data | – | league not in the data | – |
| 2022-01-05 | Kacper Kozlowski | Pogon Szczecin | €11m | 2020-21 | not in the data | – | league not in the data | – |
| 2022-01-30 | Deniz Undav | Union SG | €7m | 2020-21 | not in the data | – | league not in the data | – |
| 2022-07-01 | Julio Enciso | Libertad | €11.6m | 2021-22 | not in the data | – | league not in the data | – |
| 2022-07-01 | Simon Adingra | Nordsjaelland | €8m | 2021-22 | Danish Superliga | 1052 | wider (basic) | 0.47 (50) |
| 2022-08-16 | Pervis Estupiñán | Villarreal | €17.8m | 2021-22 | LaLiga | 1575 | top-5 data | – |
| 2022-09-01 | Billy Gilmour | Chelsea | €8.3m | 2021-22 | Premier League | 1858 | top-5 data | – |
| 2023-01-01 | Facundo Buonanotte | Rosario Central | €6m | 2021-22 | not in the data | – | league not in the data | – |
| 2023-01-26 | Mark O'Mahony | Cork City | €0.1m | 2021-22 | not in the data | – | league not in the data | – |
| 2023-01-30 | Yasin Ayari | AIK | €4m | 2021-22 | not in the data | – | league not in the data | – |
| 2023-07-01 | João Pedro | Watford | €34.2m | 2022-23 | not in the data | – | league not in the data | – |
| 2023-07-03 | Bart Verbruggen | RSC Anderlecht | €20m | 2022-23 | Belgian Pro League | 1530 | wider (basic) | 0.00 (45) |
| 2023-07-26 | Igor Julio | Fiorentina | €16.5m | 2022-23 | Serie A | 2059 | top-5 data | – |
| 2023-08-29 | Carlos Baleba | Lille | €27m | 2022-23 | Ligue 1 | 472 | under 900 minutes | – |
| 2024-01-01 | Adrian Mazilu | FCV Farul | €3m | 2022-23 | not in the data | – | league not in the data | – |
| 2024-01-20 | Valentín Barco | Boca Juniors | €9.2m | 2022-23 | not in the data | – | league not in the data | – |
| 2024-07-01 | Ibrahim Osman | Nordsjaelland | €19.5m | 2023-24 | Danish Superliga | 1314 | wider (basic) | 0.25 (15) |
| 2024-07-01 | Yankuba Minteh | Newcastle | €35m | 2023-24 | Eredivisie | 1462 | wider (basic) | 0.63 (74) |
| 2024-07-05 | Mats Wieffer | Feyenoord | €32m | 2023-24 | Eredivisie | 2591 | wider (basic) | 0.18 (79) |
| 2024-07-12 | Malick Yalcouyé | IFK Göteborg | €7m | 2023-24 | not in the data | – | league not in the data | – |
| 2024-08-14 | Brajan Gruda | Mainz | €31.5m | 2023-24 | Bundesliga | 1650 | top-5 data | – |
| 2024-08-19 | Georginio Rutter | Leeds | €46.7m | 2023-24 | not in the data | – | league not in the data | – |
| 2024-08-24 | Ferdi Kadıoğlu | Fenerbahçe | €30m | 2023-24 | Süper Lig | 3328 | wider (basic) | 0.11 (59) |
| 2024-08-26 | Matt O'Riley | Celtic | €29.5m | 2023-24 | Scottish Premiership | 2815 | wider (basic) | 0.49 (90) |
| 2025-01-01 | Diego Gómez | Miami | €13m | 2023-24 | not in the data | – | league not in the data | – |
| 2025-01-31 | Eiran Cashin | Derby | €10.8m | 2023-24 | not in the data | – | league not in the data | – |
| 2025-02-03 | Stefanos Tzimas | 1.FC Nuremberg | €26.5m | 2023-24 | Greek Super League | 279 | under 900 minutes | – |
| 2025-07-01 | Nils Ramming | E. Frankfurt II | €0.8m | 2024-25 | not in the data | – | league not in the data | – |
| 2025-07-01 | Charalampos Kostoulas | Olympiacos | €35m | 2024-25 | Greek Super League | 1177 | wider (basic) | 0.31 (24) |
| 2025-07-01 | Tom Watson | Sunderland | €12m | 2024-25 | not in the data | – | league not in the data | – |
| 2025-07-01 | Diego Coppola | Hellas Verona | €11m | 2024-25 | Serie A | 2926 | top-5 data | – |
| 2025-07-05 | Maxim De Cuyper | Club Brugge | €20m | 2024-25 | Belgian Pro League | 2212 | wider (basic) | 0.20 (85) |

## Limits

- **Estimates, not measurements.** The error is the cross-validated error on top-5 players; for other leagues it is probably larger, because the league discount is itself uncertain.
- **Only attacking output is discounted.** Tackles and interceptions depend more on how much a team defends than on league level, and there is no data here to estimate a defensive factor. Defensive estimates from weaker leagues may be too high.
- **Part season.** The Sofascore file stops on 20 April 2026, before the last rounds; per-90 rates are used, so this matters little for ranking.
- **Club and position.** Current club from FC 27 (October 2026) or Transfermarkt (July 2026); several players have since moved, some to top-5 clubs. Position from the FC 27 card where linked, else Transfermarkt.
- **Not covered:** the Championship, Scandinavia outside Denmark, Austria, Switzerland, Czechia, South America and Asia. Rutter and João Pedro (Championship) and Mitoma (Japan) stay invisible.
- **Brighton check positions** are Transfermarkt's current ones: Wieffer, a midfielder at Feyenoord, is compared with defenders because Transfermarkt now lists him as one.

Built with `python -m ai_scout wider`. Files: `05_wider_candidates.csv` (every scored player and role estimate), `05_league_factors.csv`, `05_brighton_wider.csv`.
