# Fun with Language: the Grammar Guide. Written for Fun with Language.
#
# Copyright (C) 2026 Chase and the Sona team. GPL-3.0-or-later.

TOPICS = [
    ("Nouns", """A noun names a person, place, thing or idea.
Examples: teacher, Texas, guitar, happiness.
A common noun names any one of a kind: city. A proper noun names one in particular and starts with a capital letter: Houston.
Most nouns add s to mean more than one: one dog, two dogs. Words ending in s, x, z, ch or sh add es: box, boxes.
Some change in their own way: child, children; mouse, mice; foot, feet."""),
    ("Pronouns", """A pronoun stands in for a noun, so you do not repeat it.
Subject pronouns do the action: I, you, he, she, it, we, they.
Object pronouns receive it: me, you, him, her, it, us, them.
Say "She and I went", because you would say "I went". Say "between you and me", because you would say "between us".
Possessive pronouns show who owns something, and never take an apostrophe: yours, hers, its, ours, theirs."""),
    ("Verbs", """A verb tells what someone does or what something is: run, think, is, seem.
Verbs change for time. Present: I walk. Past: I walked. Future: I will walk.
Regular verbs add ed for the past. Irregular verbs have their own past forms: go, went, gone; see, saw, seen; write, wrote, written.
The verb must agree with its subject: she walks, they walk."""),
    ("Adjectives and adverbs", """An adjective describes a noun: a quiet room, the room is quiet.
An adverb describes a verb, an adjective or another adverb: she spoke quietly, very quiet.
Many adverbs end in ly, but not all: fast, well, soon.
Use good for things and well for actions: a good singer sings well.
Comparing two: taller, more careful. Comparing three or more: tallest, most careful."""),
    ("Sentences", """A sentence needs a subject and a verb, and makes a complete thought.
The dog barked. Subject: the dog. Verb: barked.
A fragment is missing one of them: "Because it rained." Finish the thought: "We stayed in because it rained."
A run-on joins two sentences with no word or mark between them. Fix it with a period, a semicolon, or a comma and a joining word such as and, but or so."""),
    ("Commas", """Use a comma between items in a list: eggs, milk, and bread.
Use a comma before and, but, or, so or yet when it joins two full sentences: It was late, but we kept going.
Use a comma after an opening word or phrase: After dinner, we played cards.
Use commas around extra information: My brother, who lives in Ohio, is visiting.
Use a comma when you speak to someone by name: Thanks, Josh."""),
    ("Apostrophes", """An apostrophe shows ownership or a missing letter.
Ownership: the cat's bowl (one cat), the cats' bowls (more than one cat), the children's room.
Missing letters: do not becomes don't, it is becomes it's, they are becomes they're.
Never use an apostrophe just to make a plural: one apple, two apples."""),
    ("Words that sound alike", """Their, there, they're: their is owned by them; there is a place; they're means they are.
Your, you're: your is owned by you; you're means you are.
Its, it's: its is owned by it; it's means it is.
To, too, two: to a place; too means also or very; two is the number.
Then, than: then is about time; than compares.
Affect, effect: affect is usually the verb; effect is usually the noun."""),
    ("Capital letters", """Start every sentence with a capital letter.
Use capitals for names of people, places, days, months, holidays, languages and titles: Monday, July, Spanish, Uncle Ray.
The word I is always a capital.
Seasons do not take a capital unless they start a sentence: spring, winter."""),
    ("End marks", """A period ends a statement: The store is open.
A question mark ends a question: Is the store open?
An exclamation point shows strong feeling: The store is open!
Use exclamation points rarely, so they keep their punch."""),
    ("Quotation marks", """Quotation marks go around someone's exact words.
"I'm ready," she said. He asked, "Are you coming?"
In American English, commas and periods go inside the closing quotation mark.
Use them for titles of short works too, such as songs and stories."""),
    ("Spelling tips", """I before e, except after c, or when it sounds like ay, as in neighbor and weigh. There are exceptions: weird, seize, their.
When adding an ending that starts with a vowel, a silent e is usually dropped: make, making.
A short vowel before a single consonant often doubles it: hop, hopping; run, running.
A y after a consonant becomes i before most endings: happy, happier, happiness.
When in doubt, type the word into Spelling Help."""),
]

# The Grammar Quiz: questions on the topics above, written for Fun with
# Language. (level, topic, question, choices, the right choice from 1, why)
QUESTIONS = [
    ("easy", "Nouns", "Which word is a noun?", ["quickly", "guitar", "blue"], 2,
     "A guitar is a thing, so guitar is a noun."),
    ("easy", "Nouns", "What is the plural of box?", ["boxs", "boxes", "boxies"], 2,
     "Words ending in x add es."),
    ("medium", "Nouns", "What is the plural of mouse?", ["mouses", "mice", "mousen"], 2,
     "Mouse changes in its own way: mice."),
    ("hard", "Nouns", "Which is a proper noun?", ["city", "Houston", "river"], 2,
     "A proper noun names one place in particular and takes a capital letter."),
    ("easy", "Pronouns", "Choose the right words: blank went to the store.", ["Me and him", "He and I", "Him and I"], 2,
     "You would say he went and I went, so: He and I."),
    ("medium", "Pronouns", "Choose the right words: This is between you and blank.", ["I", "me", "myself"], 2,
     "You would say between us, so: between you and me."),
    ("hard", "Pronouns", "Which possessive is written right?", ["her's", "hers", "hers'"], 2,
     "Possessive pronouns never take an apostrophe."),
    ("easy", "Verbs", "Which word is a verb?", ["run", "happy", "table"], 1,
     "Run tells what someone does."),
    ("medium", "Verbs", "What is the past of go?", ["goed", "went", "gone"], 2,
     "Go is irregular: go, went, gone."),
    ("hard", "Verbs", "Choose the right verb: She blank to school every day.", ["walk", "walks", "walking"], 2,
     "The verb agrees with its subject: she walks."),
    ("easy", "Adjectives and adverbs", "Which word is an adverb?", ["quiet", "quietly", "quieter"], 2,
     "Quietly describes how something is done."),
    ("medium", "Adjectives and adverbs", "Choose the right word: She sings blank.", ["good", "well", "goodly"], 2,
     "Well is for actions, good is for things."),
    ("hard", "Adjectives and adverbs", "Comparing three or more trees, the oak is the blank.", ["taller", "tallest", "most tall"], 2,
     "For three or more, use est: tallest."),
    ("easy", "Sentences", "Which is a complete sentence?", ["Because it rained.", "The dog barked.", "Running fast."], 2,
     "The dog barked has a subject and a verb and is a full thought."),
    ("medium", "Sentences", "Which is a run-on?", ["I was tired, so I slept.", "I was tired I slept.", "I was tired. I slept."], 2,
     "Two sentences with nothing between them make a run-on."),
    ("hard", "Sentences", "In: The old car stopped, what is the subject?", ["the old car", "stopped", "old"], 1,
     "The subject is who or what does the action: the old car."),
    ("easy", "Commas", "Where does the comma go? Thanks blank Josh.", ["after Thanks", "after Josh", "nowhere"], 1,
     "Use a comma when you speak to someone by name: Thanks, Josh."),
    ("medium", "Commas", "Which is right?", ["After dinner we, played cards.", "After dinner, we played cards.", "After, dinner we played cards."], 2,
     "Put a comma after an opening phrase."),
    ("hard", "Commas", "Which is right?", ["It was late but, we kept going.", "It was late, but we kept going.", "It was, late but we kept going."], 2,
     "Put the comma before but when it joins two full sentences."),
    ("easy", "Apostrophes", "What is the short form of do not?", ["dont", "don't", "do'nt"], 2,
     "The apostrophe takes the place of the missing o."),
    ("medium", "Apostrophes", "The bowls of more than one cat are the blank bowls.", ["cat's", "cats'", "cats"], 2,
     "For more than one owner ending in s, the apostrophe goes after the s."),
    ("hard", "Apostrophes", "Which plural is written right?", ["two apple's", "two apples", "two apples'"], 2,
     "Never use an apostrophe just to make a plural."),
    ("easy", "Words that sound alike", "Choose the right word: blank coming at noon.", ["Their", "There", "They're"], 3,
     "They're means they are."),
    ("medium", "Words that sound alike", "Choose the right word: The dog wagged blank tail.", ["its", "it's", "its'"], 1,
     "Its, with no apostrophe, means belonging to it."),
    ("hard", "Words that sound alike", "Choose the right word: She is taller blank me.", ["then", "than", "thane"], 2,
     "Than compares; then is about time."),
    ("easy", "Capital letters", "Which needs a capital letter?", ["monday", "winter", "table"], 1,
     "Days of the week take a capital: Monday."),
    ("medium", "Capital letters", "Which is written right?", ["I like Spring.", "I like spring.", "i like spring."], 2,
     "Seasons do not take a capital, and I is always a capital."),
    ("hard", "Capital letters", "Which is written right?", ["We speak spanish.", "We speak Spanish.", "we speak Spanish."], 2,
     "Languages take a capital letter, and so does the start of a sentence."),
    ("easy", "End marks", "What ends a question?", ["a period", "a question mark", "a comma"], 2,
     "A question ends with a question mark."),
    ("medium", "End marks", "What ends this? The store is open", ["a period", "a question mark", "a comma"], 1,
     "A statement ends with a period."),
    ("hard", "End marks", "Which shows strong feeling?", ["a period", "an exclamation point", "a semicolon"], 2,
     "An exclamation point shows strong feeling."),
    ("easy", "Quotation marks", "What do quotation marks go around?", ["someone's exact words", "every name", "numbers"], 1,
     "Quotation marks go around exact words."),
    ("medium", "Quotation marks", "In American English, where does the period go?", ["inside the closing quotation mark", "outside it", "before the opening one"], 1,
     "Commas and periods go inside the closing quotation mark."),
    ("hard", "Quotation marks", "Which title takes quotation marks?", ["a song", "a whole book", "a newspaper"], 1,
     "Titles of short works, such as songs, take quotation marks."),
    ("easy", "Spelling tips", "Which is spelled right?", ["recieve", "receive", "receeve"], 2,
     "I before e, except after c: receive."),
    ("medium", "Spelling tips", "Add ing to make:", ["makeing", "making", "makking"], 2,
     "Drop the silent e before an ending that starts with a vowel."),
    ("hard", "Spelling tips", "Add er to happy:", ["happyer", "happier", "happer"], 2,
     "A y after a consonant becomes i: happier."),
]
