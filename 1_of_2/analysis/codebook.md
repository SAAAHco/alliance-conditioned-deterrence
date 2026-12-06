# Codebook

This file defines the two tables that hold the matched incidents and the responses to them, the rules by which
the wording of the responses was coded, and the outcomes that are derived for each incident.

| File | What it holds |
|---|---|
| `data/incidents.csv` | The 31 matched incidents, one row each, with the passage that documents the act |
| `data/responses.csv` | The 85 responses, one row each, with the passage that documents the response |
| `analysis/coding_terms.csv` | The lists of terms with which the wording of the statements is coded |
| `analysis/code_responses.py` | The script that applies the lists; it writes `data/responses_coded.csv` |
| `data/response_texts.csv` | The text that is searched for each statement: the passage and 1,000 characters of its source on each side |
| `data/responses_coded.csv` | The responses with the coded values and, beside them, the terms that produced each value |
| `analysis/coding_sensitivity.py` | The checks on the coding; it writes the four `data/coding_sensitivity*.csv` tables |
| `data/conditions_table.csv` | The incidents as conditions and outcomes, written by `analysis/conditions_analysis.py` |

## 1. Incidents

One row of `data/incidents.csv` is one incident. Each row names the saved source it rests on (`source_file`)
and quotes the passage that documents the act (`evidence_quote`). Identifiers that begin with T mark an actor
that is a NATO ally of the target; identifiers that begin with R mark an actor outside the alliance, or one
suspected to be.

| Column | Meaning |
|---|---|
| `incident_id` | T01 to T15 and R01 to R17 |
| `pair` | The matched group, 1 to 13. An incident that serves in two groups carries both numbers |
| `actor`, `target` | The state that acted and the state acted against. Words in brackets qualify the name and are not part of it |
| `actor_relation` | The actor's relation to the target and to the two organisations |
| `target_in_nato`, `target_in_eu` | Membership of the target |
| `date_start`, `date_end` | First and last day. A month or a year is given where the day is not on file |
| `domain` | Air (crewed, uncrewed, balloons, radar lock), sea surface, seabed, border, or legal act |
| `what` | The act in one or two sentences |
| `legal_clarity`, `legal_note` | See below |
| `attribution`, `attribution_note` | See below |
| `armed`, `platforms`, `over_land_or_inhabited`, `damage_or_casualties` | Severity, in the words of the source |
| `third_party_interference` | Effects on third parties, such as civil air traffic |
| `duration`, `escalation` | How long the act lasted, and interception, engagement, or use of force |
| `eu_nato_response_search` | Which records were searched for responses. For four incidents only the sources of the target state were searched, and the outcomes of the European Union are then left empty |
| `source_file`, `evidence_quote` | The saved source and the passage that documents the act |
| `asked_nato`, `asked_eu` | Whether the target asked the organisation for a specific collective act (see below) |
| `asked_basis`, `asked_source_file`, `asked_quote` | The reason for the value, and the source and passage behind a request |
| `over_land`, `harm` | The two conditions defined below, yes or no |

### legal_clarity

- **1**: unlawful on either side's reading: overflight of territory, entry within six nautical miles, entry into
  airspace or waters that nobody contests, removal of another state's border markers.
- **2**: rests on a contested claim: the band between six and ten nautical miles of Greek airspace, an
  undelimited continental shelf or exclusive economic zone, a legal act whose validity the parties dispute,
  acts outside territorial waters whose wrongfulness depends on unproven intent or on contested jurisdiction,
  such as damage to a cable in an exclusive economic zone, and acts that the actor bases on the licence of an
  authority that only it recognises, such as drilling off the north of Cyprus.
- **3**: procedural only: the flight-plan rule inside a flight information region. No matched incident carries
  this code.
- **lawful**: lawful on its face, whatever its purpose: passage or an exercise in another state's exclusive
  economic zone, a state's own baselines drawn in line with the law of the sea.
- **na**: no territory or zone is entered, for example a radar lock in international airspace.

Legal clarity is assigned to each incident from its description. It is not inferred from the domain.

### attribution

Attribution concerns who acted, not whether the act took place. Where the accused state denies the facts
themselves, attribution follows the target's identification and the denial is recorded in the note.

- **certain**: the actor is identified by the target state on direct evidence (state aircraft or ships
  intercepted and identified, a published act, a named vessel, the target's own sensor records), even if the
  actor denies the facts.
- **probable**: a link to the actor is asserted by officials on indirect evidence and is not proven.
- **unclear**: officials say they could not identify who did it, or the evidence points to non-state actors
  with an unproven state role.

### Conditions

- **asked_nato** and **asked_eu**, recorded separately: the target requested a specific collective act from
  the organisation: consultations under Article 4, a meeting or a statement of a Council, sanctions or another
  measure, a reinforcement. Informing or briefing allies or institutions, sending them evidence, and
  protesting to the actor do not count. A yes rests on a quoted passage in a saved source that shows the
  request.
- **over_land**: the aircraft or object passed over the land territory of the target or over an inhabited
  place, or fell or was recovered there.
- **harm**: the act caused physical damage, the closure of an airport or of a border crossing with flights or
  traffic stopped, the loss of an aircraft, a vessel, or equipment, or casualties. Surveys that were suspended
  and a restriction on part of the airspace without flights stopped do not count.

## 2. Responses

One row of `data/responses.csv` is one response act: a statement, a set of remarks, the paragraphs of a longer
text that address the incident, a legal act, or a step taken. The quoted passage is the evidence that the
response exists.

| Column | Meaning |
|---|---|
| `response_id` | A001 to A085 |
| `incident_id` | The incident answered. A text that answers several incidents lists them, separated by semicolons |
| `date`, `days_after_incident` | The day of the response, and the days from the first day of the incident. The count is empty where either day is not on file |
| `responder` | The body or the person, with the occasion |
| `scope` | EU, NATO, national (the target state), third state, or actor |
| `level` | The rank of the responder, for example European Council, High Representative, North Atlantic Council, Secretary General, national ministry |
| `statement_about_the_act` | Whether the row holds the responder's own words about the act (see below) |
| `consultation` | A consultation or meeting that the response records, such as consultations under Article 4 |
| `material_measure` | A measure that the response records, such as a deployment or a sanctions framework |
| `quote`, `source_file` | The passage that documents the response, and the saved source it was read from |
| `source_kind` | primary: the responder's own document. secondary: a press report, or another body's text, that carries the response. report: a research report |
| `note` | Anything a reader needs in order to read the row correctly |
| `counts_in_summary` | no for one row, a meeting that followed an earlier incident with the same vessel. It is kept for the record and left out of every count |

### Is the row a statement about the act?

`statement_about_the_act` is no, and the wording is not coded, when the row is

1. a legal act that only amends a list or renews a framework;
2. a step by the target or by an organisation that is on file without the responder's own words about the
   act: a deployment, an interception, a boarding, a suspension of talks, a border closure, reported by a
   third party or recorded in another body's text;
3. a step, a statement, or a denial by the actor, or by the state that is accused of the act;
4. a finding of fact by police or investigators.

When the announcement of a step is on file in the responder's own words, the announcement is a statement.
Seventy-three rows are statements about the act and 12 are not.

## 3. The wording of the statements

`analysis/code_responses.py` codes five features of every statement about the act from the lists in
`analysis/coding_terms.csv`. The coding involves no judgement at the time it is run: the same files give the
same values.

### The text that is searched

For each statement the script takes the passage and 1,000 characters of the saved source on each side. Before
the search, quotation marks, dashes, and white space are brought to one form, and the lines that head a saved
source (its address, the date it was read, a title, and a note) are removed. The search ignores case and
matches whole words. A term is written as a pattern, so that `violat\w*` finds violation, violated, and
violating, and a pattern may allow a few words between two parts of a phrase.

The saved sources are pages and articles of third parties and are not redistributed. The text searched is
therefore stored in `data/response_texts.csv` (the passage, and the characters before and after it), and the
script reads it from there when a saved source is not at hand.

### names_actor

The states of an incident are taken from the columns `actor` and `target` of the incident table. Each state
has a list of terms: its name, the adjective, the capital, and in two cases a name in common use for its
government.

- **yes**: a term for a state that carried out the act occurs in the text.
- **both**: terms for the actor and for the target both occur, the text addresses the two together (the two
  names joined by "and"; "both sides", "both parties", "both countries", "both allies"; "the two allies"), and
  no term of the next variable occurs. This is the text that speaks to two parties to a dispute.
- **no**: no term for a state that carried out the act occurs.
- **na**: the row is not a statement about the act.

The analysis counts yes alone as naming the actor.

### calls_it_a_violation

The variable records whether the text treats the act as wrongful conduct. It is **yes** when a term of one of
three lists occurs:

- (a) a legal label: violation, breach, infringement, incursion, intrusion, illegal, unlawful, unauthorised,
  null and void, contrary to law, legally unfounded, no legal effect, disregard of international law;
- (b) a label of hostile wrongdoing: attack, hybrid, sabotage, provocation, aggression, reckless,
  unacceptable, hostile act, escalatory, or an escalation that the text calls serious, dangerous, deliberate,
  unprecedented, major, grave, or significant;
- (c) a word of condemnation: condemn, deplore, denounce, reject, protest, summon, démarche.

It is **no** when none occurs: the text expresses concern, regret, or solidarity, urges restraint or dialogue,
or describes the act without one of these labels. It is **na** when the row is not a statement about the act.
Three phrases are taken out of the text before the search, because they refer to the war against Ukraine and
not to the act: "war of aggression", "aggression against Ukraine", and "attacks on Ukraine".

### Frames

Each frame is yes or no, and more than one may be yes.

- **frame_bilateral** is yes when a term occurs that presents the matter as a difference between two states
  that they should settle themselves: both sides or the parties; their differences, open or outstanding
  issues; resolving or settling differences or disputes; disputes to be settled by dialogue, negotiation, or a
  court; dialogue with the actor, talks or contacts between the two; mediation; de-confliction,
  confidence-building measures, exploratory talks; the International Court of Justice, adjudication,
  arbitration.
- **frame_law** is yes when a term of law or of legal entitlement occurs: international law, the law of the
  sea, a named convention or treaty, sovereignty or sovereign rights, territorial integrity, jurisdiction,
  illegality (illegal, unlawful, unauthorised, null and void, legally unfounded, no legal effect), the words
  violation, breach, or infringement applied to airspace, waters, borders, sovereignty, rights, or territory,
  and freedom of navigation or overflight.
- **frame_security** is yes when a term of one of two lists occurs.
  - *Danger or stability*: threat, danger, European, regional, allied, or maritime security, the security of
    Europe, the Union, the Alliance, or the region, stability or a stable and secure environment,
    destabilisation, undermining unity, cohesion, or security, hybrid, escalation, and Europe's or the Union's
    airspace, borders, or territory.
  - *Collective defence*: Article 4 or Article 5, deterrence, collective defence, the defence of allied
    territory or airspace, NATO or allied airspace, territory, or soil, reinforcement, Sentry and enhanced
    vigilance, the indivisible security of the Alliance, the external borders of the Union, and, for NATO
    responders only, solidarity.

  Eight kinds of phrase are taken out of the text before the search for this frame: the name of a body
  (Security Council), of a policy or strategy, of an organisation (security and co-operation), or of a
  meeting on security; a risk to the safety of flights or of navigation alone; a text that says the act posed
  no threat; a general appeal to avoid or prevent escalation; and an appeal to settle a difference "in a
  spirit of solidarity". An expression of the European Union's solidarity with a member state is political
  support and is not counted as a frame.

`security_wording` records which of the two lists produced the security frame: danger or stability, collective
defence, both kinds, or none. `terms_found` lists, for each variable, the terms that were found in the text.

The exact patterns, 72 terms to search for and 11 phrases to leave out, are the rows of
`analysis/coding_terms.csv`. A row with an entry under `applies_to` counts only for responders of that scope.

### What the lists cannot do

A list of terms cannot tell who is speaking or what a term refers to. A text may carry a reporter's sentence
beside the official's words, or the other party's accusation, or a label that is applied to a different act.
Three things follow.

1. Every value is stored with the terms that produced it, so that it can be checked against the source.
2. `analysis/coding_sensitivity.py` repeats the coding and every comparison that rests on it with the passage
   alone and with 300, 600, 1,500, and 2,000 characters on each side, on the statements saved from the
   responders' own documents alone, and with each of the 72 terms left out in turn.
3. The lists were drawn up from the definitions above and refined by inspecting, in context, the terms found
   in the statements of this study. They have not been tested on other texts or against trained readers.

## 4. Outcomes for each incident

`analysis/conditions_analysis.py` writes `data/conditions_table.csv`, one row per incident.

| Column | Meaning |
|---|---|
| `OUTSIDER` | 1 when the actor is not a NATO ally of the target |
| `ASKED_NATO`, `ASKED_EU`, `ASKED` | The target asked NATO, the European Union, or either |
| `CLEAR` | Legal clarity 1 |
| `CERTAIN` | Attribution certain |
| `OVERLAND`, `HARM` | The two conditions of section 1 |
| `MARITIME` | The domain is not air: sea, seabed, border, or legal act |
| `nato_council_text` | A statement of the North Atlantic Council on the incident is on file |
| `nato_names_and_condemns` | A statement by a NATO body has names_actor yes and calls_it_a_violation yes |
| `eu_names_and_condemns_within_7_days` | A statement by a body of the European Union at the level of the Council or above (the High Representative, the President of the Commission or of the European Council, the Council, the European Council) has both values within seven days of the first day |
| `european_council_text` | European Council conclusions address the incident |
| `collective_measure` | A body of the European Union or NATO took a defensive deployment or a restriction on the actor. A measure that was only announced or requested, a mechanism between the two parties, and a measure that was withdrawn do not count |
| `days_to_first_national_statement`, `days_to_first_eu_statement`, `days_to_first_nato_statement` | Days from the first day of the incident to the first statement about the act |
| `measure_kinds` | The kinds of measure recorded for the incident |

Day counts and the outcome within seven days are defined for incidents with a single date, that is, a first
and a last day no more than eight days apart. The two outcomes of the European Union are left empty for the
incidents whose European Union and NATO responses were not searched. The two outcomes that involve names_actor
and calls_it_a_violation rest on the coded wording; the others rest on dated documents.

`analysis/response_components.py` sets the same incidents out by component of the response (speed, level,
attribution, framing, Article 4, material measures, institutional and media attention). Its level of response
differs from `nato_council_text` in one respect: an incident counts there as addressed by the North Atlantic
Council when the Council issued a statement on it or met on it, so that an incident followed by a Council meeting
and a statement of the Secretary General is counted there and not here.
