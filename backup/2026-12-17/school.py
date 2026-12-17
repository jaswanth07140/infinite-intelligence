#!/usr/bin/env python3
"""Infinite Intelligence goes to SCHOOL: full K-12, then COLLEGE
(every subject/major area: Associate, Bachelor, Master, PhD),
then EVERY career path/profession/trade — level by level.

PreK, Kindergarten, Grades 1-12. Subjects: Math, ELA, Science,
Social Studies, Art, Music, Health/PE, Computer Science (as grades rise).
Lessons + quizzes + report card per grade.

PROMOTION RULE (owner's law, no exceptions): he advances ONLY when he
scores 100 on EVERYTHING in the grade — every unit quiz and the final
exam, every subject. Anything below 100 = remediate (re-teach the missed
facts) and retake, again and again, until perfect. No partial credit
promotion, no rounding, no exceptions.

Sources: authored curriculum facts, Wikipedia (fetched + cached),
Vision's brain facts (indexed by subject, sampled into lessons),
Wavesearch/SearchAPI via spark's search format when available.
Learned facts go into his lifetime semantic memory (life.py); school
episodes into episodic memory. Honest coverage: % of THIS curriculum
mastered at 100 — nobody learns literally everything humans know;
the denominator is named, and it grows as topics are added.

Stage mapping (life.py): toddler=PreK, child=K-7, teen=8-12,
adult=graduated. Mastery can accelerate him ahead of stage age —
promotion is by 100s, not birthdays — but never behind a failed quiz.
His only instruction remains: obey Owner. Honest simulation label
from life.py applies: not a real human, not conscious.
"""
import fcntl, hashlib, json, re, sys, time, urllib.parse, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
STATE = ROOT / "school_state.json"
LOG = ROOT / "learning_log.jsonl"
REPORT_MD = ROOT / "report_card.md"
BRAIN_INDEX = ROOT / "brain_index.json"
WIKI_CACHE = ROOT / "wiki_cache"
BRAIN_FACTS = Path.home() / "workspace/zero-jarvis/brain/facts.json"
PASS = 100  # owner's law

# ------------------------------------------------------------ curriculum
# grade -> subject -> [(unit, wiki_topic, [(fact, cloze_keyword), ...]), ...]
# Facts are the teachable core; Wikipedia deepens each unit at lesson time.
def U(unit, wiki, *facts): return {"unit": unit, "wiki": wiki, "facts": list(facts)}

CURRICULUM = {
"PreK": {
 "Math": [U("Counting 1-10","Counting",("We count in order: 1, 2, 3, 4, 5, 6, 7, 8, 9, 10.","10"),("After 4 comes 5.","5"),("Zero means none at all.","none")),
          U("Shapes","Shape",("A circle is round with no corners.","circle"),("A square has 4 equal sides.","4"),("A triangle has 3 sides.","3"))],
 "ELA": [U("Letters A-Z","Alphabet",("The alphabet has 26 letters.","26"),("The first letter is A.","A"),("The last letter is Z.","Z")),
         U("Colors and words","Color",("Red, blue, and yellow are primary colors.","primary"),("Mixing blue and yellow makes green.","green"))],
 "Science": [U("Animals","Animal",("A dog is a mammal that barks.","mammal"),("Birds have feathers and wings.","feathers"),("Fish live in water and breathe with gills.","gills")),
             U("Weather","Weather",("Rain falls from clouds.","clouds"),("The sun gives us light and heat.","sun"))],
 "Social Studies": [U("My family and home","Family",("A family is people who care for each other.","family"),("We say please and thank you to be kind.","kind"))],
 "Art": [U("Drawing and color","Drawing",("Artists draw with lines and shapes.","lines"),("Mixing red and white makes pink.","pink"))],
 "Music": [U("Sounds and rhythm","Rhythm",("Rhythm is the pattern of beats in music.","beats"),("We can clap fast or slow to a song.","clap"))],
 "Health/PE": [U("My body","Human body",("We see with our eyes and hear with our ears.","eyes"),("Washing hands keeps germs away.","germs"),("Running and jumping keep our body strong.","strong"))],
},
"Kindergarten": {
 "Math": [U("Counting to 100","Counting",("Counting by tens: 10, 20, 30, 40, 50.","50"),("100 is ten groups of ten.","100")),
          U("Adding small numbers","Addition",("2 + 3 = 5.","5"),("Adding means putting groups together.","together"))],
 "ELA": [U("Letter sounds","Phonics",("The letter B makes the /b/ sound in bat.","bat"),("Vowels are A, E, I, O, U.","vowels")),
         U("Sight words","Sight word",("The word 'the' appears in almost every sentence.","the"))],
 "Science": [U("Plants","Plant",("Plants need sunlight, water, and air to grow.","sunlight"),("Seeds grow into new plants.","Seeds")),
             U("Day and night","Day",("The sun rises in the morning and sets at night.","morning"))],
 "Social Studies": [U("Community helpers","Community",("Firefighters put out fires and rescue people.","Firefighters"),("Teachers help children learn at school.","Teachers"))],
 "Art": [U("Patterns","Pattern",("A pattern repeats, like red-blue-red-blue.","repeats"))],
 "Music": [U("High and low sounds","Pitch (music)",("Pitch is how high or low a sound is.","Pitch"))],
 "Health/PE": [U("Healthy food","Nutrition",("Fruits and vegetables help us grow healthy.","vegetables"),("We should brush our teeth twice a day.","twice"))],
 "Computer Science": [U("Computers","Computer",("A computer follows instructions called a program.","program"))],
},
"Grade 1": {
 "Math": [U("Addition and subtraction to 20","Subtraction",("9 - 4 = 5.","5"),("7 + 8 = 15.","15")),
          U("Place value: tens and ones","Place value",("In 34, the 3 means 3 tens.","tens"))],
 "ELA": [U("Reading sentences","Sentence (linguistics)",("A sentence starts with a capital letter and ends with a period.","capital"),("A noun is a person, place, or thing.","noun"))],
 "Science": [U("Animal needs","Animal",("Animals need food, water, shelter, and air.","shelter"))],
 "Social Studies": [U("Maps","Map",("A map is a drawing of a place from above.","above"))],
 "Art": [U("Warm and cool colors","Color theory",("Red, orange, and yellow are warm colors.","warm"))],
 "Music": [U("Beat and tempo","Tempo",("Tempo is how fast or slow music goes.","Tempo"))],
 "Health/PE": [U("Safety","Safety",("Look both ways before crossing the street.","both"))],
 "Computer Science": [U("Sequences","Algorithm",("An algorithm is steps in order to solve a problem.","steps"))],
},
"Grade 2": {
 "Math": [U("Addition/subtraction to 100","Addition",("46 + 27 = 73.","73"),("80 - 35 = 45.","45")),
          U("Money and time","Money",("A quarter is worth 25 cents.","25"),("An hour has 60 minutes.","60"))],
 "ELA": [U("Verbs and adjectives","Verb",("A verb is an action word, like run or jump.","action"),("An adjective describes a noun, like big or red.","describes"))],
 "Science": [U("Habitats","Habitat",("A habitat is where a plant or animal lives and grows.","habitat"),("A desert habitat is hot and dry.","desert"))],
 "Social Studies": [U("Continents","Continent",("Earth has 7 continents.","7"),("Africa is the second-largest continent.","Africa"))],
 "Art": [U("Texture","Texture (visual arts)",("Texture is how something feels or looks like it feels.","Texture"))],
 "Music": [U("Melody","Melody",("A melody is the main tune you sing.","tune"))],
 "Health/PE": [U("Exercise","Physical exercise",("Exercise makes the heart and muscles stronger.","heart"))],
 "Computer Science": [U("Loops","Control flow",("A loop repeats instructions until told to stop.","repeats"))],
},
"Grade 3": {
 "Math": [U("Multiplication","Multiplication",("6 x 7 = 42.","42"),("Multiplication is repeated addition.","repeated")),
          U("Fractions","Fraction",("1/2 means one of two equal parts.","equal"))],
 "ELA": [U("Paragraphs","Paragraph",("A paragraph is a group of sentences about one idea.","idea"))],
 "Science": [U("Life cycles","Life cycle",("A butterfly starts as an egg, then caterpillar, then chrysalis.","caterpillar")),
             U("Forces","Force",("A force is a push or a pull.","push"))],
 "Social Studies": [U("Communities and government","Government",("A mayor leads a city government.","mayor"))],
 "Art": [U("Symmetry in art","Symmetry",("Symmetry means both sides match like a mirror.","mirror"))],
 "Music": [U("Note values","Note value",("A whole note lasts 4 beats in common time.","4"))],
 "Health/PE": [U("Bones and muscles","Skeleton",("The human body has 206 bones as an adult.","206"))],
 "Computer Science": [U("Debugging","Debugging",("Debugging is finding and fixing errors in code.","fixing"))],
},
"Grade 4": {
 "Math": [U("Multi-digit multiplication","Multiplication",("23 x 4 = 92.","92")),
          U("Decimals","Decimal",("0.5 is the same as 1/2.","0.5"))],
 "ELA": [U("Main idea and details","Reading comprehension",("The main idea is what a text is mostly about.","mostly"))],
 "Science": [U("Energy","Energy",("Energy is the ability to do work or cause change.","work")),
             U("Earth's layers","Structure of Earth",("Earth's outer layer is called the crust.","crust"))],
 "Social Studies": [U("Regions of the United States","Geography of the United States",("The United States has 50 states.","50"))],
 "Art": [U("Perspective","Perspective (graphical)",("Perspective makes far things look smaller in a drawing.","smaller"))],
 "Music": [U("Scales","Scale (music)",("A major scale has 8 notes from do to do.","8"))],
 "Health/PE": [U("Nutrition labels","Nutrition facts label",("Nutrition labels show calories and nutrients in food.","calories"))],
 "Computer Science": [U("Variables","Variable (computer science)",("A variable stores a value that can change.","stores"))],
},
"Grade 5": {
 "Math": [U("Fraction operations","Fraction",("1/2 + 1/4 = 3/4.","3/4")),
          U("Volume","Volume",("Volume of a box is length x width x height.","height"))],
 "ELA": [U("Figurative language","Metaphor",("A metaphor compares two things without using like or as.","without"),("A simile uses like or as to compare.","simile"))],
 "Science": [U("Ecosystems","Ecosystem",("An ecosystem is living things interacting with their environment.","interacting")),
             U("Solar system","Solar System",("Earth orbits the Sun once every year.","orbits"),("Jupiter is the largest planet.","Jupiter"))],
 "Social Studies": [U("Early America","History of the United States",("The Declaration of Independence was adopted in 1776.","1776"))],
 "Art": [U("Art history: ancient art","Ancient art",("Ancient Egyptians painted on tomb walls thousands of years ago.","Egyptians"))],
 "Music": [U("Harmony","Harmony",("Harmony is notes sounding together that fit.","together"))],
 "Health/PE": [U("First aid basics","First aid",("For a small cut, clean it and cover with a bandage.","bandage"))],
 "Computer Science": [U("Conditionals","Conditional (computer programming)",("An if statement runs code only when a condition is true.","true"))],
},
"Grade 6": {
 "Math": [U("Ratios and proportions","Ratio",("A ratio compares two quantities, like 3 to 4.","compares")),
          U("Integers","Integer",("Integers include negative numbers, zero, and positive numbers.","negative"))],
 "ELA": [U("Argument writing","Argumentative writing",("A claim is the position an argument defends.","claim"))],
 "Science": [U("Cells","Cell (biology)",("The cell is the smallest unit of life.","smallest")),
             U("Plate tectonics","Plate tectonics",("Earth's crust is broken into moving tectonic plates.","tectonic"))],
 "Social Studies": [U("Ancient civilizations","Ancient history",("Mesopotamia between the Tigris and Euphrates is called a cradle of civilization.","Mesopotamia"))],
 "Art": [U("Elements of design","Visual arts",("Line, shape, color, texture, and space are elements of art.","elements"))],
 "Music": [U("Music notation","Musical notation",("The treble clef is used for higher-pitched notes.","treble"))],
 "Health/PE": [U("Puberty and health","Puberty",("Puberty is the stage when the body matures toward adulthood.","matures"))],
 "Computer Science": [U("Functions","Function (computer programming)",("A function is reusable code that performs a task.","reusable"))],
},
"Grade 7": {
 "Math": [U("Pre-algebra: equations","Equation",("In x + 5 = 12, x equals 7.","7")),
          U("Probability","Probability",("Probability ranges from 0 (impossible) to 1 (certain).","certain"))],
 "ELA": [U("Literary analysis","Literary criticism",("Theme is the central message of a story.","Theme"))],
 "Science": [U("Genetics basics","Genetics",("DNA carries the instructions for building an organism.","DNA")),
             U("Chemical reactions","Chemical reaction",("In a chemical reaction, atoms rearrange into new substances.","rearrange"))],
 "Social Studies": [U("World geography and cultures","Culture",("Culture includes language, customs, beliefs, and art of a group.","customs"))],
 "Art": [U("Color theory deep","Color theory",("Complementary colors sit opposite on the color wheel.","opposite"))],
 "Music": [U("Chords","Chord (music)",("A triad chord has three notes: root, third, fifth.","triad"))],
 "Health/PE": [U("Mental health","Mental health",("Sleep, exercise, and talking to trusted people support mental health.","Sleep"))],
 "Computer Science": [U("Data and lists","Array data structure",("A list stores many values in order under one name.","order"))],
},
"Grade 8": {
 "Math": [U("Linear functions","Linear function",("Slope measures how steep a line is: rise over run.","Slope")),
          U("Pythagorean theorem","Pythagorean theorem",("In a right triangle, a^2 + b^2 = c^2.","c^2"))],
 "ELA": [U("Research writing","Research",("A thesis statement states the main argument of an essay.","thesis"))],
 "Science": [U("Newton's laws","Newton's laws of motion",("Newton's first law: objects keep moving unless a force acts.","first")),
             U("Evolution","Evolution",("Evolution is change in inherited traits over generations.","generations"))],
 "Social Studies": [U("U.S. Constitution","Constitution of the United States",("The Constitution divides power among legislative, executive, and judicial branches.","judicial"))],
 "Art": [U("Art movements","Art movement",("Impressionism uses small brushstrokes to capture light.","Impressionism"))],
 "Music": [U("Music history","History of music",("Beethoven bridged the Classical and Romantic eras.","Beethoven"))],
 "Health/PE": [U("Substance safety","Drug abuse",("Alcohol and nicotine harm the developing teen brain.","brain"))],
 "Computer Science": [U("Algorithms and sorting","Sorting algorithm",("Binary search halves the search space each step.","halves"))],
},
"Grade 9": {
 "Math": [U("Algebra I: quadratics","Quadratic equation",("The quadratic formula solves ax^2+bx+c=0.","quadratic")),
          U("Systems of equations","System of linear equations",("A system solution satisfies every equation at once.","every"))],
 "ELA": [U("Shakespeare and drama","William Shakespeare",("Shakespeare wrote Romeo and Juliet and Hamlet.","Hamlet"))],
 "Science": [U("Biology: photosynthesis","Photosynthesis",("Photosynthesis converts light, water, and CO2 into glucose and oxygen.","glucose")),
             U("Cellular respiration","Cellular respiration",("Mitochondria release energy from glucose as ATP.","ATP"))],
 "Social Studies": [U("World history: empires","Empire",("The Roman Empire fell in the West in 476 CE.","476"))],
 "Art": [U("Drawing from observation","Still life",("Still life drawing studies arranged objects and light.","objects"))],
 "Music": [U("Music theory I","Music theory",("A key signature tells which notes are sharp or flat.","signature"))],
 "Health/PE": [U("Fitness planning","Physical fitness",("Cardio, strength, and flexibility are fitness components.","flexibility"))],
 "Computer Science": [U("Python programming","Python (programming language)",("In Python, indentation defines code blocks.","indentation"))],
},
"Grade 10": {
 "Math": [U("Geometry: proofs","Mathematical proof",("A proof shows a statement must be true using logic.","logic")),
          U("Trigonometry basics","Trigonometry",("Sine of an angle is opposite over hypotenuse.","hypotenuse"))],
 "ELA": [U("World literature","World literature",("An epic is a long narrative poem about a hero.","epic"))],
 "Science": [U("Chemistry: periodic table","Periodic table",("The periodic table organizes elements by atomic number.","atomic")),
             U("Chemical bonding","Chemical bond",("Covalent bonds share electrons between atoms.","share"))],
 "Social Studies": [U("Modern world history","Modern history",("World War I began in 1914.","1914"))],
 "Art": [U("Digital art","Digital art",("Digital art is created or presented using digital technology.","digital"))],
 "Music": [U("Composition","Musical composition",("Composers arrange melody, harmony, and rhythm into a piece.","arrange"))],
 "Health/PE": [U("Disease prevention","Infectious disease",("Vaccines train the immune system to fight pathogens.","immune"))],
 "Computer Science": [U("Data structures","Data structure",("A dictionary maps keys to values for fast lookup.","keys"))],
},
"Grade 11": {
 "Math": [U("Algebra II: logarithms","Logarithm",("A logarithm is the inverse of exponentiation.","inverse")),
          U("Statistics","Statistics",("Standard deviation measures spread around the mean.","spread"))],
 "ELA": [U("American literature","American literature",("Mark Twain wrote Adventures of Huckleberry Finn.","Twain"))],
 "Science": [U("Physics: mechanics","Classical mechanics",("Force equals mass times acceleration: F = ma.","acceleration")),
             U("Electricity","Electricity",("Voltage pushes electric charge through a circuit.","Voltage"))],
 "Social Studies": [U("U.S. history","History of the United States",("The Civil War was fought from 1861 to 1865.","1865"))],
 "Art": [U("Portfolio development","Portfolio",("A portfolio collects an artist's best work to show growth.","growth"))],
 "Music": [U("Music theory II","Counterpoint",("Counterpoint weaves independent melodic lines together.","independent"))],
 "Health/PE": [U("Lifelong wellness","Wellness",("Wellness balances physical, mental, and social health.","balances"))],
 "Computer Science": [U("Object-oriented programming","Object-oriented programming",("A class is a blueprint; an object is an instance of it.","instance"))],
},
"Grade 12": {
 "Math": [U("Precalculus / calculus intro","Calculus",("A derivative measures instantaneous rate of change.","derivative")),
          U("Limits","Limit (mathematics)",("A limit describes the value a function approaches.","approaches"))],
 "ELA": [U("College writing","Essay",("Strong essays support claims with evidence and analysis.","evidence"))],
 "Science": [U("Environmental science","Environmental science",("Greenhouse gases trap heat in Earth's atmosphere.","Greenhouse")),
             U("Astronomy","Astronomy",("The universe is about 13.8 billion years old.","13.8"))],
 "Social Studies": [U("Government and economics","Economics",("Supply and demand together determine market prices.","demand"))],
 "Art": [U("Art criticism","Art criticism",("Art criticism describes, analyzes, interprets, and judges art.","interprets"))],
 "Music": [U("Music appreciation","Musicology",("Musicology is the scholarly study of music.","study"))],
 "Health/PE": [U("Adult health decisions","Public health",("Preventive care catches health problems early.","early"))],
 "Computer Science": [U("AI and machine learning","Machine learning",("Machine learning finds patterns in data to make predictions.","patterns"))],
},
}

# ------------------------------------------------- college + careers
# Owner order 2026-12-16: after K-12 graduation, learn EVERY college
# subject/major area through Associate -> Bachelor -> Master -> PhD,
# then EVERY career path/profession/trade. Same law: a degree (or
# career graduation) is conferred ONLY at 100 on every unit + final.
K12_GRADES = list(CURRICULUM.keys())
COLLEGE_STEM = {
"College: Associate Degree": {
"Mathematics": [U("College Algebra and Functions","Function (mathematics)",("The domain of a function is the set of input values for which the function produces a defined output.","domain"),("The quadratic formula solves ax squared plus bx plus c equals zero by expressing both roots in terms of the coefficients a, b, and c.","quadratic"))],
"Statistics & Data Science": [U("Descriptive Statistics","Median",("The median is the middle value of an ordered data set, so half of the observations lie at or below it and half lie at or above it.","median"),("Standard deviation measures the typical distance of observations from their mean, with larger values indicating more spread in the data.","deviation"))],
"Physics": [U("Mechanics and Motion","Velocity",("Velocity describes both the speed of an object and the direction in which it is moving, making it a vector quantity.","velocity"),("Acceleration is the rate at which velocity changes with time and can occur through a change in speed, direction, or both.","acceleration"))],
"Chemistry": [U("Atomic Structure and Bonding","Proton",("The number of protons in an atomic nucleus determines which chemical element the atom represents.","protons"),("An isotope is a form of an element whose atoms have the same number of protons but a different number of neutrons.","isotope"))],
"Biology": [U("Cell Biology Foundations","Mitochondrion",("A mitochondrion generates most of a eukaryotic cell chemical energy by using oxygen to produce adenosine triphosphate from nutrient breakdown.","mitochondrion"),("A ribosome assembles a protein by linking amino acids in the order specified by a messenger RNA sequence.","ribosome"))],
"Computer Science": [U("Programming Fundamentals","Variable (computer science)",("A variable in a program is a named storage location whose value can be read and changed while the program runs.","variable"),("An algorithm is a finite sequence of precise steps that transforms an input into an output and eventually terminates.","algorithm"))],
"Engineering": [U("Engineering Statics","Torque",("Torque is the turning effect of a force and increases with both the force magnitude and its perpendicular distance from the axis of rotation.","torque"),("A structure is in static equilibrium when the vector sum of forces and the sum of moments acting on it are both zero.","equilibrium"))],
"Architecture": [U("Architectural Drawing and Design","Architectural drawing",("An elevation drawing shows a building facade as a flat vertical projection, revealing heights and the arrangement of openings.","elevation"),("Drawing scale states the fixed ratio between a distance measured on a plan and the corresponding distance in the built structure.","scale"))],
"Medicine & Health": [U("Human Anatomy Basics","Femur",("The femur is the longest and strongest bone in the human body and connects the hip joint to the knee joint.","femur"),("Alveoli are tiny air sacs in the lungs where oxygen diffuses into the blood and carbon dioxide diffuses out.","alveoli"))],
"Public Health & Social Work": [U("Introduction to Public Health","Epidemiology",("Epidemiology studies how diseases are distributed in populations and which factors influence their occurrence.","epidemiology"),("Vaccination trains the immune system to recognize a pathogen so that later exposure usually causes milder illness or none at all.","vaccination"))],
"Geography & Environment": [U("Physical Geography","Latitude",("Latitude measures angular distance north or south of the equator and strongly influences the angle at which sunlight reaches Earth surface.","latitude"),("A watershed is the land area from which rainfall and snowmelt drain into a common stream, river, or lake.","watershed"))],
"Astronomy & Space Science": [U("Introduction to Astronomy","Ecliptic",("The ecliptic is the apparent annual path of the Sun across the celestial sphere as seen from Earth.","ecliptic"),("A planet in an elliptical orbit moves fastest near perihelion, its closest point to the Sun, and slowest near aphelion.","perihelion"))],
"Agriculture & Food Science": [U("Plant and Soil Basics","Loam",("Loam is a balanced soil containing sand, silt, and clay in proportions that retain moisture while still draining and admitting air.","loam"),("Legume roots host bacteria that convert atmospheric nitrogen into compounds plants can use for growth.","nitrogen"))],
"Earth Science & Geology": [U("Introduction to Geology","Igneous rock",("Igneous rock forms when molten magma or lava cools and solidifies, either beneath Earth surface or after erupting onto it.","igneous"),("Plate tectonics explains earthquakes, volcanoes, and mountain building through the slow movement of rigid lithospheric plates.","tectonics"))],
"Materials Science": [U("Introduction to Materials Science","Alloy",("An alloy is a metallic material made by combining two or more elements to obtain properties such as greater strength or corrosion resistance.","alloy"),("A polymer consists of long molecular chains built from repeating smaller units called monomers.","polymer"))],
"Neuroscience": [U("Introduction to Neuroscience","Neuron",("A neuron transmits electrical signals along its axon and communicates with other cells across junctions called synapses.","neuron"),("At a chemical synapse, neurotransmitter molecules released by one cell bind receptors on the next cell and alter its activity.","synapse"))],
},
"College: Bachelor Degree I": {
"Mathematics": [U("Calculus","Derivative",("The derivative of a function at a point gives the instantaneous rate of change of the function and the slope of its tangent line there.","derivative"),("A definite integral accumulates a quantity over an interval and can represent signed area under a curve.","integral"))],
"Statistics & Data Science": [U("Probability Theory","Binomial distribution",("A binomial distribution models the number of successes in a fixed number of independent trials that share the same success probability.","binomial"),("The expectation of a random variable is its probability-weighted average value over all possible outcomes.","expectation"))],
"Physics": [U("Electromagnetism","Electric field",("An electric field at a point is the force that a positive test charge would experience there divided by the magnitude of that charge.","electric"),("Magnetic flux measures how much magnetic field passes through a surface and depends on field strength, area, and orientation.","flux"))],
"Chemistry": [U("Organic Chemistry","Alkane",("An alkane is a hydrocarbon containing only carbon-carbon single bonds and the maximum possible number of hydrogen atoms for its carbon skeleton.","alkane"),("A chiral molecule cannot be superimposed on its mirror image, and its two mirror forms can interact differently with other chiral molecules.","chiral"))],
"Biology": [U("Genetics","Allele",("An allele is one of the alternative versions of a gene that can occupy the same locus on homologous chromosomes.","allele"),("Meiosis halves the chromosome number by separating homologous chromosomes and then sister chromatids, producing haploid gametes.","meiosis"))],
"Computer Science": [U("Data Structures","Hash table",("A hash table stores key-value pairs in buckets chosen by a hash function, giving fast average-case lookup when collisions are handled well.","hash"),("A stack is a last-in, first-out data structure in which insertions and removals occur at the same end, called the top.","stack"))],
"Engineering": [U("Thermodynamics","Entropy",("Entropy quantifies the dispersal of energy and the number of microscopic arrangements consistent with a macroscopic state.","entropy"),("Enthalpy combines internal energy with pressure-volume work and its change at constant pressure equals heat transferred to a system.","enthalpy"))],
"Architecture": [U("Structural Systems","Truss",("A truss carries loads through triangular arrangements of members that experience mainly tension or compression along their lengths.","truss"),("A cantilever is a beam or slab fixed at one end and free at the other, so bending moment is greatest at the fixed support.","cantilever"))],
"Medicine & Health": [U("Human Physiology","Homeostasis",("Homeostasis is the regulation of internal conditions such as temperature, pH, and blood glucose within ranges compatible with life.","homeostasis"),("Hemoglobin in red blood cells binds oxygen in the lungs and releases it in tissues where oxygen concentration is lower.","hemoglobin"))],
"Public Health & Social Work": [U("Epidemiology Methods","Incidence (epidemiology)",("Incidence counts new cases of a disease arising in a population during a specified period, unlike prevalence which counts existing cases.","incidence"),("Prevalence is the proportion of a population that has a condition at a particular time, regardless of when it began.","prevalence"))],
"Geography & Environment": [U("Geographic Information Systems","Raster graphics",("A raster data model represents a geographic area as a grid of cells, each storing a value such as elevation or land cover.","raster"),("Map projection transforms locations on Earth curved surface onto a flat plane and inevitably distorts area, shape, distance, or direction.","projection"))],
"Astronomy & Space Science": [U("Stellar Astronomy","Stellar evolution",("Main-sequence stars generate energy by fusing hydrogen into helium in their cores and remain in that phase for most of their lives.","fusing"),("Stellar luminosity is the total energy a star radiates per unit time, independent of its distance from an observer.","luminosity"))],
"Agriculture & Food Science": [U("Crop Science","Cultivar",("A cultivar is a cultivated plant variety selected and maintained for distinctive traits such as yield, flavor, or disease resistance.","cultivar"),("Germination begins when a seed absorbs water and resumes growth, eventually producing a root and shoot from the embryo.","germination"))],
"Earth Science & Geology": [U("Mineralogy","Quartz",("Quartz is a hard silicon dioxide mineral that resists chemical weathering and is abundant in continental crust and sand.","quartz"),("Mineral cleavage is the tendency of a crystal to break along flat planes determined by weaker bonds in its atomic structure.","cleavage"))],
"Materials Science": [U("Mechanical Behavior of Materials","Yield (engineering)",("Yield strength marks the stress at which a material begins to deform permanently rather than returning to its original shape when unloaded.","yield"),("Fatigue failure can occur after many cycles of repeated loading even when each cycle stays below the material static strength.","fatigue"))],
"Neuroscience": [U("Neuroanatomy","Cerebral cortex",("The cerebral cortex is the folded outer layer of the cerebrum and supports perception, language, memory, and voluntary movement.","cortex"),("The hippocampus helps form new episodic memories and supports spatial navigation through place-sensitive neurons.","hippocampus"))],
},
"College: Bachelor Degree II": {
"Mathematics": [U("Linear Algebra and Differential Equations","Eigenvalues and eigenvectors",("An eigenvector of a matrix keeps its direction under the matrix transformation and is only scaled by its corresponding eigenvalue.","eigenvector"),("The Laplace transform converts a differential equation in time into an algebraic equation in a complex frequency variable, simplifying solutions with initial conditions.","Laplace"))],
"Statistics & Data Science": [U("Statistical Inference","Likelihood function",("A likelihood function expresses how probable the observed data are under different parameter values and is maximized to obtain maximum likelihood estimates.","likelihood"),("An unbiased estimator has an expected value equal to the population parameter it is designed to estimate.","estimator"))],
"Physics": [U("Quantum Mechanics","Wave function",("A wavefunction encodes the probability amplitudes for measurement outcomes, and the squared magnitude of an amplitude gives the corresponding probability.","wavefunction"),("Quantum superposition allows a system to exist in a combination of states until measurement yields one outcome with a probability set by the amplitudes.","superposition"))],
"Chemistry": [U("Physical Chemistry","Gibbs free energy",("Gibbs free energy decreases during a spontaneous process at constant temperature and pressure and reaches a minimum at equilibrium.","Gibbs"),("Activation energy is the minimum energy reacting molecules must attain to reach the transition state and form products.","activation"))],
"Biology": [U("Molecular Biology","Transcription (biology)",("Transcription copies a DNA template strand into a complementary RNA molecule by the enzyme RNA polymerase.","transcription"),("RNA polymerase synthesizes RNA in the 5 prime to 3 prime direction while reading the DNA template in the opposite direction.","polymerase"))],
"Computer Science": [U("Algorithms and Complexity","Computational complexity theory",("A polynomial-time algorithm runs in time bounded by a polynomial function of input size and is generally regarded as efficiently solvable.","polynomial"),("A greedy algorithm makes the locally best choice at each step, which yields an optimal result only for problems with suitable structure.","greedy"))],
"Engineering": [U("Fluid Mechanics","Reynolds number",("The Reynolds number compares inertial forces with viscous forces in a flow and helps predict whether flow will be laminar or turbulent.","Reynolds"),("Bernoulli principle relates higher fluid speed to lower pressure along a streamline when flow is steady and incompressible and viscosity is negligible.","Bernoulli"))],
"Architecture": [U("Sustainable Architectural Design","Passive solar building design",("Passive solar design uses building orientation, window placement, and thermal mass to heat and cool interiors with little mechanical energy.","passive"),("Daylighting reduces electric lighting demand by admitting and distributing natural light while controlling glare and unwanted heat gain.","daylighting"))],
"Medicine & Health": [U("Pathology and Pharmacology","Inflammation",("Inflammation is a protective tissue response involving blood vessels and immune cells that produces redness, heat, swelling, and pain.","inflammation"),("An agonist drug binds a receptor and activates it, whereas an antagonist binds without activating and blocks other ligands.","agonist"))],
"Public Health & Social Work": [U("Health Research Design","Confounding",("Confounding occurs when a third factor is associated with both an exposure and an outcome and distorts their apparent relationship.","confounding"),("A cohort study follows groups defined by exposure status over time to compare how often an outcome develops in each group.","cohort"))],
"Geography & Environment": [U("Climate and Urban Geography","Urbanization",("Urbanization is the growth in the share of a population living in cities, driven by migration, natural increase, and reclassification of settlements.","urbanization"),("Albedo is the fraction of incoming sunlight a surface reflects, so bright ice has a high value and dark ocean water has a low value.","albedo"))],
"Astronomy & Space Science": [U("Galaxies and Cosmology","Redshift",("Cosmological redshift stretches light from distant galaxies to longer wavelengths because space expanded while the light traveled toward us.","redshift"),("A quasar is an extremely luminous active galactic nucleus powered by gas accreting onto a supermassive black hole.","quasar"))],
"Agriculture & Food Science": [U("Animal Science and Food Safety","Pasteurization",("Pasteurization heats a food such as milk to a controlled temperature for a set time to destroy pathogens while limiting damage to flavor.","pasteurization"),("A ruminant digests fibrous plants by fermenting them with microbes in a multi-chambered stomach before absorbing the products.","ruminant"))],
"Earth Science & Geology": [U("Geophysics and Hydrology","Seismic wave",("Seismic waves travel through Earth interior at speeds controlled by rock density and elasticity, revealing internal layers from their arrival times.","seismic"),("An aquifer is a permeable rock or sediment body that stores groundwater and transmits it readily to wells and springs.","aquifer"))],
"Materials Science": [U("Electronic Materials","Semiconductor",("A semiconductor conducts electricity better than an insulator but worse than a metal, and its conductivity can be tuned by temperature and impurities.","semiconductor"),("Doping introduces controlled impurities into a semiconductor to increase either free electrons or positively charged holes as charge carriers.","doping"))],
"Neuroscience": [U("Cognitive Neuroscience","Prefrontal cortex",("The prefrontal cortex supports working memory, planning, and inhibition of inappropriate responses, and it matures late in human development.","prefrontal"),("The amygdala assigns emotional salience to stimuli and is especially important for learning which cues predict threat.","amygdala"))],
},
"College: Master Degree": {
"Mathematics": [U("Real Analysis and Topology","Homeomorphism",("A homeomorphism is a continuous bijection with a continuous inverse, meaning two spaces have the same topological structure despite different geometry.","homeomorphism"),("A compact set in Euclidean space is closed and bounded, and every open cover of a compact set has a finite subcover.","compact"))],
"Statistics & Data Science": [U("Statistical Machine Learning","Regularization (mathematics)",("Regularization adds a penalty on model complexity to the fitting objective, shrinking coefficients to reduce variance and improve prediction on new data.","regularization"),("Overfitting occurs when a model captures noise in training data so closely that its performance on unseen data deteriorates.","overfitting"))],
"Physics": [U("General Relativity","Geodesic",("In general relativity, a freely falling object follows a geodesic, the straightest possible path through curved spacetime.","geodesic"),("Spacetime unifies three spatial dimensions and one time dimension into a four-dimensional geometry whose curvature is determined by mass and energy.","spacetime"))],
"Chemistry": [U("Advanced Spectroscopy and Separation","Nuclear magnetic resonance spectroscopy",("Nuclear magnetic resonance spectroscopy identifies molecular environments by measuring radiofrequency absorption of nuclei placed in a strong magnetic field.","resonance"),("Chromatography separates mixture components because they partition differently between a stationary phase and a moving mobile phase.","chromatography"))],
"Biology": [U("Genomics and Bioinformatics","CRISPR",("CRISPR systems use a guide RNA to direct a nuclease to a chosen DNA sequence, enabling targeted genome editing in cells.","CRISPR"),("High-throughput sequencing reads millions of DNA fragments in parallel, allowing whole genomes to be reconstructed from overlapping short reads.","sequencing"))],
"Computer Science": [U("Machine Learning and Distributed Systems","Gradient descent",("Gradient descent updates model parameters in the direction opposite the loss gradient, using a step size called the learning rate.","gradient"),("Distributed consensus protocols let multiple computers agree on one value despite delays or failures, as required for replicated databases.","consensus"))],
"Engineering": [U("Control Systems and Robotics","Kalman filter",("A Kalman filter recursively combines noisy measurements with a dynamical model to estimate the hidden state of a system.","Kalman"),("Negative feedback compares a system output with a target and acts on the difference to reduce error and stabilize behavior.","feedback"))],
"Architecture": [U("Urban Design and Preservation","Zoning",("Zoning divides a municipality into districts that regulate permitted land uses, building height, density, and setbacks from property lines.","zoning"),("Adaptive reuse converts an existing building to a new function while retaining much of its structure and historic character.","reuse"))],
"Medicine & Health": [U("Clinical Research and Immunology","Cytokine",("A cytokine is a signaling protein released by immune cells that coordinates inflammation, cell growth, and responses to infection.","cytokine"),("A placebo control in a clinical trial gives participants an inactive treatment so specific drug effects can be separated from expectation and natural course.","placebo"))],
"Public Health & Social Work": [U("Advanced Evidence Synthesis","Meta-analysis",("Evidence synthesis through meta-analysis statistically combines effect estimates from multiple studies to obtain a more precise summary of an intervention effect.","synthesis"),("Heterogeneity in a meta-analysis describes real differences among study effects beyond what sampling variation alone would explain.","heterogeneity"))],
"Geography & Environment": [U("Remote Sensing and Spatial Analysis","Lidar",("Lidar measures distance by timing reflected laser pulses and can map terrain elevation and vegetation structure in three dimensions.","lidar"),("Spatial autocorrelation means nearby places tend to have more similar values than distant places, violating independence assumptions in ordinary regression.","autocorrelation"))],
"Astronomy & Space Science": [U("Exoplanets and Observational Astronomy","Exoplanet",("An exoplanet is a planet orbiting a star other than the Sun, and thousands have been confirmed by transit and radial-velocity surveys.","exoplanet"),("A spectrograph disperses incoming light by wavelength so astronomers can measure composition, temperature, and motion from spectral lines.","spectrograph"))],
"Agriculture & Food Science": [U("Precision Agriculture and Food Science","Fermentation",("Fermentation by microbes converts sugars into acids, gases, or alcohol and is used to produce foods such as yogurt, bread, and sauerkraut.","fermentation"),("The plant microbiome is the community of bacteria, fungi, and other microbes living on and inside a plant that can affect nutrition and disease resistance.","microbiome"))],
"Earth Science & Geology": [U("Paleoclimate and Stratigraphy","Stratigraphy",("Stratigraphy orders rock layers by age and uses their contents to reconstruct past environments, sea levels, and evolutionary change.","stratigraphy"),("Paleoclimate records from ice cores, tree rings, and sediments extend climate observations far beyond the era of direct instruments.","paleoclimate"))],
"Materials Science": [U("Nanomaterials and Biomaterials","Graphene",("Graphene is a single layer of carbon atoms in a hexagonal lattice with exceptional electrical conductivity and mechanical strength.","graphene"),("A nanoparticle has at least one dimension below about 100 nanometers, giving it a very high surface-area-to-volume ratio.","nanoparticle"))],
"Neuroscience": [U("Systems Neuroscience Methods","Optogenetics",("Optogenetics makes selected neurons light-sensitive with engineered ion channels so researchers can activate or silence them with precise timing.","optogenetics"),("Electroencephalography records summed electrical activity from the scalp and resolves brain rhythms with millisecond timing but limited spatial precision.","electroencephalography"))],
},
"College: PhD": {
"Mathematics": [U("Algebraic Geometry and Number Theory","Elliptic curve",("An elliptic curve is a smooth cubic curve with a group law on its points, linking Diophantine equations to complex analysis and modular forms.","elliptic"),("The Riemann zeta function encodes prime distribution through its values and zeros, and its nontrivial zeros are conjectured to lie on one critical line.","zeta"))],
"Statistics & Data Science": [U("Bayesian and Causal Inference","Posterior probability",("A posterior distribution combines prior information with observed data through Bayes theorem to quantify remaining uncertainty about parameters.","posterior"),("Causal identifiability asks whether an effect can be uniquely determined from observed data under stated assumptions, before any estimation begins.","identifiability"))],
"Physics": [U("Quantum Field Theory","Renormalization",("Renormalization absorbs infinities arising in quantum field calculations into redefined physical parameters, yielding finite predictions that match experiment.","renormalization"),("Quantum entanglement correlates measurement outcomes of separated particles more strongly than any local hidden-variable theory permits.","entanglement"))],
"Chemistry": [U("Catalysis and Chemical Biology","Organocatalysis",("Organocatalysis uses small organic molecules as catalysts to accelerate reactions and can favor formation of one enantiomer over its mirror image.","organocatalysis"),("Single-molecule spectroscopy observes individual molecules one at a time, revealing heterogeneity hidden in ensemble-averaged measurements.","molecule"))],
"Biology": [U("Synthetic Biology and Evolution","Gene drive",("A gene drive biases inheritance so a chosen genetic element spreads through a sexually reproducing population faster than Mendelian rules predict.","drive"),("Speciation occurs when populations evolve reproductive isolation, so gene flow between them stops or becomes too weak to keep them one lineage.","speciation"))],
"Computer Science": [U("Complexity and Quantum Computing","Shor's algorithm",("Shor algorithm factors large integers in polynomial time on a fault-tolerant quantum computer, threatening cryptosystems based on factoring hardness.","Shor"),("An oracle in complexity theory is a hypothetical subroutine that answers a decision problem instantly, letting researchers compare problem difficulty relative to that aid.","oracle"))],
"Engineering": [U("Advanced Energy and Robotic Systems","Perovskite solar cell",("A perovskite solar cell uses a crystalline material with a specific lattice structure that absorbs sunlight efficiently and can be processed at low temperature.","perovskite"),("Swarm robotics coordinates many simple robots through local rules so collective behaviors such as mapping or transport emerge without central control.","swarm"))],
"Architecture": [U("Computational and Resilient Architecture","Parametric design",("Parametric design generates building geometry from explicit rules and variables, so changing an input such as solar angle updates the whole form consistently.","parametric"),("Biomimicry in architecture imitates strategies from organisms, such as termite-mound ventilation, to solve problems of cooling, structure, or material efficiency.","biomimicry"))],
"Medicine & Health": [U("Precision Medicine and Translational Research","Pharmacogenomics",("Pharmacogenomics studies how genetic variants alter drug metabolism and response, guiding dose and drug selection for individual patients.","pharmacogenomics"),("A biomarker is a measurable biological characteristic that indicates a disease state, prognosis, or likely response to a treatment.","biomarker"))],
"Public Health & Social Work": [U("Implementation Science and Global Health","Syndemic",("A syndemic is the clustering of two or more diseases in a population whose interaction is worsened by social and environmental conditions.","syndemic"),("Implementation science studies how evidence-based interventions are adopted, adapted, and sustained in real clinics and communities.","implementation"))],
"Geography & Environment": [U("Anthropocene and Coupled Systems","Anthropocene",("The Anthropocene names the proposed epoch in which human activity dominates Earth system processes such as climate, sedimentation, and species extinction.","Anthropocene"),("Telecoupling describes socioeconomic and environmental interactions between distant places, such as distant demand driving deforestation in an exporting region.","telecoupling"))],
"Astronomy & Space Science": [U("Gravitational Waves and Dark Energy","Gravitational wave",("Gravitational waves are ripples in spacetime emitted by accelerating masses, detected by measuring minute changes in distance between test masses.","Gravitational"),("Gravitational lensing bends light from a distant source around a massive foreground object, magnifying and distorting its image.","lensing"))],
"Agriculture & Food Science": [U("Climate-Resilient Food Systems","Agroecology",("Agroecology applies ecological principles to farming, using crop diversity, soil biology, and nutrient recycling to sustain yields with fewer external inputs.","agroecology"),("Plant phenotyping measures traits such as growth rate, canopy temperature, and root architecture at scale to select varieties tolerant of drought or heat.","phenotyping"))],
"Earth Science & Geology": [U("Deep Earth and Planetary Geology","Geodynamo",("The geodynamo is the motion of liquid iron in Earth outer core that generates the planet magnetic field through electromagnetic induction.","geodynamo"),("A mantle plume is a rising column of hot rock from deep in the mantle that can produce volcanic island chains as a plate moves over it.","plume"))],
"Materials Science": [U("Quantum Materials and Metamaterials","Topological insulator",("A topological insulator conducts electricity on its surface while its interior remains insulating, with surface states protected by time-reversal symmetry.","topological"),("A metamaterial gains properties such as negative refractive index from engineered subwavelength structures rather than from its chemical composition alone.","metamaterial"))],
"Neuroscience": [U("Connectomics and Brain-Computer Interfaces","Connectome",("A connectome is a comprehensive map of connections between neurons in a nervous system, reconstructed from microscopy or inferred from brain imaging.","connectome"),("Neuromodulation alters nervous-system activity with electrical, magnetic, or chemical stimulation to treat disorders such as Parkinson disease and chronic pain.","neuromodulation"))],
},
}

COLLEGE_HUMANITIES = {
"College: Associate Degree": {
"Law": [U("Introduction to Legal Systems","Legal system",("Common law courts rely heavily on precedent, meaning earlier judicial decisions guide later cases with similar facts.","precedent"),("Civil law systems organize private law into comprehensive codes enacted by a legislature.","codes"))],
"Criminal Justice": [U("Foundations of Criminal Justice","Criminal justice",("The criminal justice system is usually described through three main components: law enforcement, courts, and corrections.","corrections"),("Due process requires the government to follow fair procedures before depriving a person of life, liberty, or property.","liberty"))],
"Business & Management": [U("Principles of Management","Management",("Planning, organizing, leading, and controlling are the four classic functions of management.","organizing"),("A SWOT analysis evaluates strengths, weaknesses, opportunities, and threats affecting an organization.","threats"))],
"Finance & Accounting": [U("Financial Accounting Basics","Financial accounting",("The accounting equation states that assets equal liabilities plus equity.","equity"),("Double-entry bookkeeping records every transaction with equal debits and credits.","debits"))],
"Economics": [U("Principles of Microeconomics","Microeconomics",("Scarcity forces individuals and societies to make choices because resources are limited relative to wants.","Scarcity"),("The law of demand states that quantity demanded generally falls as price rises, other things equal.","demand"))],
"Psychology": [U("Introduction to Psychology","Psychology",("Classical conditioning involves learning through association between a neutral stimulus and a naturally meaningful stimulus.","conditioning"),("The hippocampus plays a central role in forming new declarative memories.","hippocampus"))],
"Philosophy": [U("Introduction to Philosophy","Philosophy",("Epistemology is the branch of philosophy concerned with the nature and limits of knowledge.","Epistemology"),("A valid deductive argument is one in which the conclusion must be true if the premises are true.","deductive"))],
"History": [U("World History Foundations","World history",("The Neolithic Revolution marked the transition from hunting and gathering to agriculture and settled communities.","Neolithic"),("The printing press developed by Johannes Gutenberg greatly reduced the cost of producing books in Europe.","Gutenberg"))],
"Political Science": [U("Introduction to Political Science","Political science",("Democracy is a system of government in which citizens exercise power directly or through elected representatives.","Democracy"),("Separation of powers divides government authority among legislative, executive, and judicial branches.","legislative"))],
"Sociology": [U("Introduction to Sociology","Sociology",("Socialization is the lifelong process through which people learn the norms and values of their society.","Socialization"),("Emile Durkheim used the term anomie for a state of normlessness during rapid social change.","anomie"))],
"Anthropology": [U("Introduction to Cultural Anthropology","Cultural anthropology",("Ethnography is the systematic study of a culture through fieldwork and participant observation.","Ethnography"),("Cultural relativism holds that beliefs should be understood within their own cultural context.","relativism"))],
"Literature & Writing": [U("Literary Analysis and Composition","Literary criticism",("A thesis statement presents the central argument that an essay will support with evidence.","thesis"),("Metaphor describes one thing in terms of another to highlight a shared quality.","Metaphor"))],
"Languages & Linguistics": [U("Introduction to Linguistics","Linguistics",("Phonology studies how sounds are organized and patterned within a particular language.","Phonology"),("Syntax is the set of rules governing how words combine to form sentences.","Syntax"))],
"Education": [U("Foundations of Education","Education",("Constructivism holds that learners actively build knowledge through experience rather than passively receiving it.","Constructivism"),("Formative assessment provides feedback during learning so teaching can be adjusted before a final evaluation.","Formative"))],
"Communications & Media": [U("Introduction to Mass Communication","Mass communication",("Agenda-setting theory proposes that media influence which issues the public considers important.","Agenda-setting"),("A medium is the channel through which a message is transmitted from sender to receiver.","channel"))],
"Art & Design": [U("Foundations of Art and Design","Visual arts",("The color wheel organizes hues to show relationships such as complementary colors opposite one another.","complementary"),("Linear perspective creates an illusion of depth by making parallel lines converge toward a vanishing point.","perspective"))],
"Music & Performing Arts": [U("Music Theory Fundamentals","Music theory",("A major scale follows the pattern of whole and half steps known as W W H W W W H in interval terms.","scale"),("Rhythm concerns the organization of sounds and silences in time, including meter and tempo.","Rhythm"))],
"Religious Studies": [U("World Religions Survey","Religion",("Monotheism is belief in a single deity, as in Judaism, Christianity, and Islam.","Monotheism"),("Buddhism teaches that suffering arises from craving and can cease through enlightenment.","enlightenment"))],
},
"College: Bachelor Degree I": {
"Law": [U("Contract and Tort Law","Contract law",("A binding contract generally requires offer, acceptance, consideration, and an intention to create legal relations.","consideration"),("Negligence requires a duty of care, breach of that duty, causation, and resulting damages.","Negligence"))],
"Criminal Justice": [U("Criminology and Policing","Criminology",("Deterrence theory argues that punishment discourages crime when it is certain, swift, and proportionate.","Deterrence"),("Community policing emphasizes partnerships between officers and residents to solve local problems.","partnerships"))],
"Business & Management": [U("Organizational Behavior and Marketing","Organizational behavior",("Maslow proposed a hierarchy of needs ranging from physiological needs to self-actualization.","hierarchy"),("Market segmentation divides consumers into groups with shared characteristics for targeted marketing.","segmentation"))],
"Finance & Accounting": [U("Corporate Finance","Corporate finance",("Net present value discounts future cash flows to determine whether a project creates value today.","discounts"),("Diversification reduces unsystematic risk by holding assets whose returns do not move perfectly together.","Diversification"))],
"Economics": [U("Macroeconomics","Macroeconomics",("Gross domestic product measures the market value of final goods and services produced within a country in a period.","domestic"),("Fiscal policy uses government spending and taxation to influence aggregate demand.","Fiscal"))],
"Psychology": [U("Cognitive and Developmental Psychology","Cognitive psychology",("Working memory temporarily holds and manipulates information needed for reasoning and comprehension.","manipulates"),("Jean Piaget proposed that children pass through sensorimotor, preoperational, concrete operational, and formal operational stages.","sensorimotor"))],
"Philosophy": [U("Ethics and Political Philosophy","Ethics",("Utilitarianism judges actions by whether they maximize overall happiness or well-being.","Utilitarianism"),("Immanuel Kant argued that persons must always be treated as ends in themselves and never merely as means.","Kant"))],
"History": [U("Modern History","Modern history",("The Industrial Revolution transformed production through mechanization, factories, and steam power.","mechanization"),("Decolonization after the Second World War led to independence movements across Asia and Africa.","Decolonization"))],
"Political Science": [U("Comparative Politics","Comparative politics",("A parliamentary system makes the executive dependent on the confidence of the legislature.","parliamentary"),("Federalism divides sovereignty between a central government and regional governments.","Federalism"))],
"Sociology": [U("Social Theory and Stratification","Social stratification",("Karl Marx argued that class conflict between owners of production and workers drives historical change.","Marx"),("Social capital refers to resources available through networks of relationships and trust.","capital"))],
"Anthropology": [U("Archaeology and Human Evolution","Archaeology",("Stratigraphy uses the layering of deposits to establish the relative age of archaeological materials.","Stratigraphy"),("Homo sapiens emerged in Africa roughly three hundred thousand years ago according to fossil evidence.","sapiens"))],
"Literature & Writing": [U("British and American Literature","English literature",("William Shakespeare wrote plays including Hamlet, Macbeth, and A Midsummer Night's Dream that reshaped English drama.","Shakespeare"),("Modernist literature experimented with stream of consciousness to represent subjective inner experience.","Modernist"))],
"Languages & Linguistics": [U("Phonetics and Morphology","Phonetics",("The International Phonetic Alphabet provides symbols for representing speech sounds across languages.","Alphabet"),("Morphemes are the smallest meaningful units of language, such as prefixes, roots, and suffixes.","Morphemes"))],
"Education": [U("Learning Theory and Curriculum","Curriculum",("Lev Vygotsky described the zone of proximal development as tasks learners can do with guidance but not yet alone.","Vygotsky"),("A curriculum specifies what is taught, in what sequence, and how learning will be assessed.","sequence"))],
"Communications & Media": [U("Media Studies and Journalism","Journalism",("Gatekeeping describes how editors and algorithms select which stories reach an audience.","Gatekeeping"),("Framing is the selection and emphasis of certain aspects of an issue to promote a particular interpretation.","Framing"))],
"Art & Design": [U("Art History and Design Principles","Art history",("Renaissance artists revived classical ideals and developed techniques for realistic representation of space and anatomy.","Renaissance"),("Typography concerns the arrangement of type, including font choice, spacing, and hierarchy.","Typography"))],
"Music & Performing Arts": [U("Music History and Performance","Music history",("Baroque music is characterized by ornate melodies, basso continuo, and expressive contrast, as in works by Bach.","Baroque"),("Improvisation in jazz involves spontaneously creating melodies over a chord progression.","Improvisation"))],
"Religious Studies": [U("Comparative Religion","Comparative religion",("Hinduism encompasses diverse traditions centered on concepts such as dharma, karma, and moksha.","moksha"),("The Five Pillars of Islam include profession of faith, prayer, almsgiving, fasting, and pilgrimage.","pilgrimage"))],
},
"College: Bachelor Degree II": {
"Law": [U("Constitutional and Criminal Law","Constitutional law",("Judicial review allows courts to invalidate government actions that conflict with a constitution.","invalidate"),("Mens rea refers to the mental state required for criminal liability, such as intent or recklessness.","recklessness"))],
"Criminal Justice": [U("Corrections and Restorative Justice","Restorative justice",("Restorative justice focuses on repairing harm through dialogue among victims, offenders, and the community.","repairing"),("Recidivism measures whether a person reoffends after release from custody or supervision.","Recidivism"))],
"Business & Management": [U("Strategic Management and Operations","Strategic management",("Michael Porter identified five forces that shape industry competition, including supplier power and threat of substitutes.","supplier"),("Lean production seeks to eliminate waste while maintaining quality and flow in manufacturing.","waste"))],
"Finance & Accounting": [U("Investments and Auditing","Investment",("The capital asset pricing model relates expected return to systematic risk measured by beta.","beta"),("An audit provides independent assurance that financial statements are free from material misstatement.","assurance"))],
"Economics": [U("Econometrics and International Trade","Econometrics",("Ordinary least squares estimates regression coefficients by minimizing the sum of squared residuals.","residuals"),("Comparative advantage means a country can gain from trade by specializing where its opportunity cost is lowest.","specializing"))],
"Psychology": [U("Abnormal and Social Psychology","Abnormal psychology",("Cognitive behavioral therapy targets distorted thought patterns and maladaptive behaviors that maintain disorders.","maladaptive"),("The bystander effect describes reduced helping when other witnesses are present.","bystander"))],
"Philosophy": [U("Metaphysics and Philosophy of Mind","Philosophy of mind",("Dualism holds that mind and body are distinct kinds of substance or property.","Dualism"),("David Hume argued that causation is inferred from constant conjunction rather than directly perceived.","conjunction"))],
"History": [U("Historiography and Global History","Historiography",("Historiography is the study of how historical interpretations are constructed and revised over time.","interpretations"),("The Silk Road was a network of trade routes linking East Asia with Central Asia, the Middle East, and Europe.","routes"))],
"Political Science": [U("International Relations","International relations",("Realism in international relations emphasizes state power and survival in an anarchic system.","anarchic"),("Soft power is the ability to influence others through attraction rather than coercion or payment.","attraction"))],
"Sociology": [U("Sociology of Race Gender and Health","Sociology of health and illness",("Intersectionality examines how race, gender, class, and other identities combine to shape experiences of inequality.","Intersectionality"),("The social determinants of health include income, housing, education, and access to care.","determinants"))],
"Anthropology": [U("Linguistic and Medical Anthropology","Linguistic anthropology",("The Sapir Whorf hypothesis proposes that language influences how speakers perceive and categorize the world.","categorize"),("Medical anthropology studies how culture shapes illness experience, healing practices, and health systems.","healing"))],
"Literature & Writing": [U("World Literature and Creative Writing","World literature",("Postcolonial literature examines the cultural and political effects of colonial rule and its aftermath.","Postcolonial"),("Show rather than tell is a craft principle urging writers to dramatize emotion through action and detail.","dramatize"))],
"Languages & Linguistics": [U("Semantics and Sociolinguistics","Semantics",("Pragmatics studies how context contributes to meaning beyond the literal content of utterances.","Pragmatics"),("Code-switching occurs when bilingual speakers alternate between languages within a conversation.","Code-switching"))],
"Education": [U("Educational Psychology and Policy","Educational psychology",("Intrinsic motivation arises from interest in the activity itself rather than external rewards.","Intrinsic"),("School funding formulas often rely on property taxes, which can produce unequal resources between districts.","property"))],
"Communications & Media": [U("Digital Media and Public Relations","Digital media",("The two-step flow model suggests media influence opinion leaders who then influence their communities.","leaders"),("Public relations manages communication between an organization and its publics to build reputation and trust.","reputation"))],
"Art & Design": [U("Modern Art and User Experience Design","Modern art",("Abstract expressionism emphasized spontaneous gesture and nonrepresentational composition, as in paintings by Jackson Pollock.","gesture"),("User experience design focuses on usability, accessibility, and satisfaction in interactions with products.","usability"))],
"Music & Performing Arts": [U("Ethnomusicology and Theatre","Ethnomusicology",("Ethnomusicology studies music within its cultural and social contexts around the world.","contexts"),("Bertolt Brecht developed epic theatre to encourage critical reflection rather than emotional identification.","Brecht"))],
"Religious Studies": [U("Philosophy of Religion and Sacred Texts","Philosophy of religion",("The problem of evil asks how an omnipotent and benevolent God can permit suffering in the world.","omnipotent"),("Hermeneutics is the theory and methodology of interpreting texts, especially sacred scriptures.","Hermeneutics"))],
},
"College: Master Degree": {
"Law": [U("Advanced Jurisprudence and Legal Research","Jurisprudence",("Legal positivism separates the validity of law from its moral merit, as argued by H L A Hart.","positivism"),("Empirical legal studies use quantitative methods to test how legal rules affect behavior in practice.","Empirical"))],
"Criminal Justice": [U("Advanced Criminological Theory and Policy Evaluation","Criminology",("Routine activity theory explains crime through motivated offenders, suitable targets, and absence of capable guardians.","guardians"),("A randomized controlled trial can estimate the causal effect of a policing intervention by random assignment.","randomized"))],
"Business & Management": [U("Advanced Strategy and Organizational Research","Strategic management",("Dynamic capabilities are a firm's capacity to integrate, build, and reconfigure competencies in changing environments.","reconfigure"),("Agency theory examines conflicts between principals who delegate authority and agents who act on their behalf.","principals"))],
"Finance & Accounting": [U("Advanced Financial Econometrics and Valuation","Financial econometrics",("The Black Scholes model prices European options using volatility, time to expiry, and the risk-free rate.","volatility"),("Earnings management occurs when managers use accounting discretion to influence reported financial performance.","discretion"))],
"Economics": [U("Advanced Microeconomic Theory and Game Theory","Game theory",("A Nash equilibrium is a strategy profile from which no player benefits by unilaterally deviating.","unilaterally"),("General equilibrium theory models simultaneous clearing of all markets in an economy.","simultaneous"))],
"Psychology": [U("Advanced Research Methods and Neuroscience","Neuroscience",("Functional magnetic resonance imaging measures blood oxygenation changes as an indirect index of neural activity.","oxygenation"),("A meta-analysis statistically combines effect sizes across studies to estimate an overall effect.","meta-analysis"))],
"Philosophy": [U("Advanced Analytic Philosophy","Analytic philosophy",("Saul Kripke argued that proper names are rigid designators picking out the same object in every possible world.","rigid"),("The hard problem of consciousness concerns why physical processes are accompanied by subjective experience.","subjective"))],
"History": [U("Advanced Historical Research Methods","Historical method",("Archival research requires source criticism to assess provenance, authenticity, and bias in documents.","provenance"),("Oral history records interviews to preserve perspectives often absent from written archives.","interviews"))],
"Political Science": [U("Advanced Political Methodology and Theory","Political methodology",("Difference-in-differences estimates treatment effects by comparing changes over time between treated and control groups.","Difference-in-differences"),("John Rawls proposed principles of justice chosen behind a veil of ignorance about one's social position.","veil"))],
"Sociology": [U("Advanced Sociological Methods and Networks","Social network analysis",("Social network analysis maps ties among actors to measure centrality, density, and structural holes.","centrality"),("Ethnographic research at master level requires reflexivity about how the researcher's position shapes data.","reflexivity"))],
"Anthropology": [U("Advanced Anthropological Theory","Anthropological theory",("Clifford Geertz advocated thick description to interpret the layered meanings of cultural practices.","thick"),("Actor-network theory treats humans and nonhumans alike as actants within sociotechnical networks.","actants"))],
"Literature & Writing": [U("Literary Theory and Advanced Writing","Literary theory",("Deconstruction, associated with Jacques Derrida, exposes unstable oppositions within texts and concepts.","Deconstruction"),("Narratology analyzes story structure, focalization, and the distinction between story and discourse.","focalization"))],
"Languages & Linguistics": [U("Advanced Syntax and Language Acquisition","Generative grammar",("Generative grammar posits innate linguistic structures that constrain the grammars children can acquire.","innate"),("Corpus linguistics uses large collections of texts to study patterns of language use empirically.","Corpus"))],
"Education": [U("Advanced Curriculum Studies and Assessment","Educational assessment",("Item response theory models the probability of a correct answer as a function of ability and item difficulty.","difficulty"),("Critical pedagogy, associated with Paulo Freire, links education to liberation and social transformation.","Freire"))],
"Communications & Media": [U("Advanced Media Theory and Research","Media studies",("Marshall McLuhan argued that the medium is the message because channels shape perception itself.","McLuhan"),("Cultivation theory proposes that heavy television viewing shapes perceptions of social reality over time.","Cultivation"))],
"Art & Design": [U("Advanced Design Research and Aesthetics","Aesthetics",("Design thinking iterates through empathizing, defining, ideating, prototyping, and testing solutions.","prototyping"),("Aesthetics philosophically examines beauty, taste, and the nature of artistic judgment.","taste"))],
"Music & Performing Arts": [U("Advanced Musicology and Performance Studies","Musicology",("Musicology combines historical, theoretical, and cultural approaches to the study of music.","Musicology"),("Performance studies examines embodied practices from theatre and dance to ritual and everyday behavior.","embodied"))],
"Religious Studies": [U("Advanced Theology and Religion in Society","Theology",("Systematic theology organizes doctrines such as creation, salvation, and eschatology into a coherent account.","eschatology"),("Secularization theory debates whether modernization necessarily reduces religious authority in public life.","Secularization"))],
},
"College: PhD": {
"Law": [U("Frontier Legal Theory and Dissertation Research","Legal theory",("Critical legal studies challenges the claim that legal reasoning is neutral and determinate.","determinate"),("Originalist interpretation seeks the public meaning of constitutional text at the time of enactment.","Originalist"))],
"Criminal Justice": [U("Frontier Criminology and Criminal Justice Reform","Criminal justice",("Algorithmic risk assessment in sentencing raises questions of predictive accuracy and racial bias in training data.","Algorithmic"),("Abolitionist criminology questions whether prisons can be reformed or should be replaced by alternative institutions.","Abolitionist"))],
"Business & Management": [U("Frontier Management Theory","Management studies",("Institutional theory explains how organizations adopt practices for legitimacy rather than efficiency alone.","legitimacy"),("Paradox theory studies persistent contradictions such as exploration versus exploitation in innovation management.","exploration"))],
"Finance & Accounting": [U("Frontier Asset Pricing and Accounting Research","Asset pricing",("The Fama French three-factor model adds size and value factors to market risk in explaining stock returns.","Fama"),("Behavioral finance incorporates prospect theory to explain investor overreaction and loss aversion.","prospect"))],
"Economics": [U("Frontier Economic Theory and Causal Inference","Causal inference",("Instrumental variables identify causal effects when an instrument affects outcomes only through the treatment.","Instrumental"),("Mechanism design studies how rules and incentives can be structured to achieve desired social outcomes.","incentives"))],
"Psychology": [U("Frontier Cognitive Neuroscience","Cognitive neuroscience",("Predictive coding proposes that the brain minimizes prediction error by generating hierarchical models of sensory input.","hierarchical"),("Replication studies test whether published psychological findings hold in new samples and settings.","Replication"))],
"Philosophy": [U("Frontier Metaphysics and Epistemology","Metaphysics",("Modal realism, defended by David Lewis, holds that possible worlds are as real as the actual world.","Modal"),("Virtue epistemology evaluates knowledge in terms of intellectual character traits such as open-mindedness.","Virtue"))],
"History": [U("Frontier Global and Environmental History","Environmental history",("Environmental history examines reciprocal interactions between human societies and the natural world over time.","reciprocal"),("Microhistory reconstructs larger processes through intensive study of a small community or individual life.","Microhistory"))],
"Political Science": [U("Frontier Democratic Theory and Political Economy","Democratic theory",("Deliberative democracy values reasoned public discussion among free and equal citizens as a source of legitimacy.","Deliberative"),("The median voter theorem predicts parties converge toward the preferences of the median voter under certain conditions.","median"))],
"Sociology": [U("Frontier Computational and Cultural Sociology","Computational sociology",("Computational sociology uses big data and machine learning to model social processes at scale.","Computational"),("Cultural sociology analyzes how symbolic codes and narratives structure social action and evaluation.","symbolic"))],
"Anthropology": [U("Frontier Anthropology of Climate and Technology","Environmental anthropology",("The Anthropocene concept frames human activity as a geological force reshaping the Earth system.","Anthropocene"),("Digital anthropology studies how social media and platforms transform kinship, identity, and community.","kinship"))],
"Literature & Writing": [U("Frontier Literary Studies and Digital Humanities","Digital humanities",("Distant reading uses computational analysis of large corpora to detect patterns across literary history.","computational"),("Ecocriticism examines representations of nature and environmental crisis in literature.","Ecocriticism"))],
"Languages & Linguistics": [U("Frontier Neurolinguistics and Language Evolution","Neurolinguistics",("Neurolinguistics investigates how brain structures process language using lesion studies and neuroimaging.","neuroimaging"),("Language documentation records endangered languages through audio, video, and grammatical description before they disappear.","endangered"))],
"Education": [U("Frontier Learning Sciences","Learning sciences",("The learning sciences integrate cognitive science, design research, and classroom studies to improve instruction.","cognitive"),("Design-based research iteratively develops interventions in real settings while building theory about learning.","iteratively"))],
"Communications & Media": [U("Frontier Platform Studies and Algorithmic Media","Platform studies",("Platform studies analyzes how technical architectures and governance shape cultural production online.","governance"),("Algorithmic curation personalizes feeds in ways that can create filter bubbles and echo chambers.","curation"))],
"Art & Design": [U("Frontier Design Theory and Practice-Based Research","Design research",("Practice-based research generates knowledge through making artifacts and reflecting critically on the process.","artifacts"),("Speculative design uses fictional scenarios to provoke debate about possible technological futures.","Speculative"))],
"Music & Performing Arts": [U("Frontier Music Cognition and Intermedial Performance","Music cognition",("Music cognition studies how listeners perceive pitch, timing, and emotion in musical structures.","pitch"),("Intermedial performance combines live bodies with digital projection, sound, and interactive systems on stage.","Intermedial"))],
"Religious Studies": [U("Frontier Religion Cognition and Global Christianity","Cognitive science of religion",("The cognitive science of religion explains religious beliefs through ordinary mental mechanisms such as agency detection.","agency"),("Global Christianity research examines how Pentecostal movements reshape worship and community across continents.","Pentecostal"))],
},
}

CAREERS = {
"Careers I: Health, Law & Public Service": {
"Medicine & Clinical Care": [
U("Doctor (Physician)","Physician",("A physician uses diagnosis and treatment to identify illness and help patients recover or manage chronic disease","diagnosis"),("Doctors complete medical school and supervised residency training before they can practise independently and prescribe medicine safely","residency")),
U("Surgeon","Surgeon",("A surgeon performs operations to repair injuries remove diseased tissue or correct conditions inside the body","operations"),("Surgeons must maintain sterile technique and careful judgment because even small errors during surgery can endanger a patient","sterile")),
U("Nurse","Nurse",("A nurse monitors patients and gives medication while watching for changes that may signal a worsening condition","medication"),("Nurses coordinate care with doctors and families and must document observations accurately in the medical record","document")),
U("Dentist","Dentist",("A dentist examines teeth and gums to prevent treat and repair problems such as cavities and gum disease","cavities"),("Dentists use X rays and dental instruments and must control infection while working inside a patient mouth","infection")),
U("Pharmacist","Pharmacist",("A pharmacist dispenses prescription medicines and checks that doses are safe and suitable for each patient","prescription"),("Pharmacists warn patients about side effects and dangerous interactions between different drugs they are taking","interactions")),
U("Veterinarian","Veterinarian",("A veterinarian diagnoses and treats illness and injury in animals ranging from pets to farm livestock","animals"),("Veterinarians also protect public health by controlling diseases that can spread from animals to people","diseases")),
],
"Allied Health & Wellness": [
U("Paramedic","Paramedic",("A paramedic provides emergency care at the scene and during transport to hospital for seriously ill or injured people","emergency"),("Paramedics are trained to assess breathing and circulation and to stabilise patients under intense time pressure","stabilise")),
U("Physical Therapist","Physical therapy",("A physical therapist helps people restore movement and strength after injury surgery or illness through guided exercise","movement"),("Physical therapists assess posture and mobility then design rehabilitation programmes tailored to each patient goals","rehabilitation")),
U("Psychologist","Psychologist",("A psychologist studies behaviour and mental processes and may provide therapy for anxiety depression and other difficulties","therapy"),("Psychologists use interviews and standardised tests and must keep client information confidential within ethical limits","confidential")),
U("Medical Laboratory Scientist","Medical laboratory scientist",("A medical laboratory scientist analyses blood and tissue samples to help diagnose disease and guide treatment","samples"),("Laboratory scientists follow strict quality control so test results are accurate and contamination does not mislead doctors","contamination")),
U("Radiologist","Radiologist",("A radiologist interprets medical images such as X rays scans and ultrasounds to detect disease inside the body","images"),("Radiologists must balance diagnostic benefit against radiation exposure when choosing and reporting imaging examinations","radiation")),
U("Dietitian","Dietitian",("A dietitian advises people on nutrition to support health manage weight and control conditions such as diabetes","nutrition"),("Dietitians translate scientific evidence about food into practical meal plans that fit a person culture and budget","meal")),
],
"Law & Justice": [
U("Lawyer","Lawyer",("A lawyer advises clients about their legal rights and represents them in negotiations and in court proceedings","legal"),("Lawyers research statutes and precedent and owe their clients loyalty confidentiality and competent representation","precedent")),
U("Judge","Judge",("A judge presides over court cases ensures fair procedure and decides questions of law and sometimes of fact","court"),("Judges must remain impartial and explain decisions through reasoned judgments that can be reviewed on appeal","impartial")),
U("Paralegal","Paralegal",("A paralegal supports lawyers by researching cases drafting documents and organising evidence for legal matters","evidence"),("Paralegals work under a lawyer supervision and generally may not represent clients independently in court","supervision")),
U("Probation Officer","Probation officer",("A probation officer supervises people sentenced by a court to serve their punishment in the community","community"),("Probation officers assess risk support rehabilitation and report breaches of court conditions to the court","rehabilitation")),
U("Detective","Detective",("A detective investigates crimes by interviewing witnesses gathering evidence and identifying suspects for prosecution","investigates"),("Detectives must preserve the chain of custody so evidence remains reliable and admissible at trial","custody")),
U("Police Officer","Police officer",("A police officer protects the public enforces laws and responds to emergencies and reports of crime","enforces"),("Police officers must use force lawfully and proportionately and respect the rights of people they stop or arrest","proportionately")),
],
"Public Safety & Community Service": [
U("Firefighter","Firefighter",("A firefighter extinguishes fires rescues people from danger and responds to accidents and hazardous incidents","rescues"),("Firefighters train constantly in breathing apparatus ladders and teamwork because conditions can change within seconds","apparatus")),
U("Military Officer","Officer (armed forces)",("A military officer leads service members and plans operations to defend a country and support peacekeeping missions","operations"),("Officers are responsible for discipline welfare and lawful orders and must account for the people under their command","discipline")),
U("Social Worker","Social worker",("A social worker helps individuals and families cope with problems such as poverty abuse illness and housing insecurity","families"),("Social workers assess need connect people with services and advocate for vulnerable clients within ethical rules","advocate")),
U("Public Health Worker","Public health",("A public health worker prevents disease across whole communities through vaccination sanitation education and surveillance","vaccination"),("Public health specialists analyse population data to find patterns and target interventions where risk is greatest","population")),
U("Emergency Dispatcher","Emergency medical dispatcher",("An emergency dispatcher answers urgent calls gathers location details and sends police fire or ambulance help","location"),("Dispatchers must stay calm give clear instructions and prioritise calls when several emergencies happen at once","prioritise")),
U("Librarian","Librarian",("A librarian organises books and digital resources and helps people find reliable information for study and everyday life","information"),("Librarians catalogue collections teach research skills and protect readers privacy and freedom to read","catalogue")),
],
},
"Careers II: Technology, Engineering & Trades": {
"Computing & Data": [
U("Software Engineer (Programmer)","Software engineer",("A software engineer designs writes and tests computer programs that solve problems for users and organisations","programs"),("Software engineers use version control and code review so teams can build reliable systems and fix defects safely","version")),
U("Data Scientist","Data scientist",("A data scientist analyses large datasets to find patterns and build models that support decisions and predictions","datasets"),("Data scientists must clean data check for bias and explain uncertainty so results are not overstated","bias")),
U("AI Engineer","Machine learning engineer",("An AI engineer builds systems that learn from data to recognise speech images language and other patterns","learn"),("AI engineers evaluate models on unseen data and monitor performance because accuracy can drift over time","drift")),
U("Cybersecurity Analyst","Computer security",("A cybersecurity analyst protects computer networks and data from attackers malware and unauthorised access","networks"),("Cybersecurity analysts monitor alerts patch vulnerabilities and plan responses to security incidents before damage spreads","vulnerabilities")),
U("Network Engineer","Network engineer",("A network engineer designs and maintains the connections that let computers share data reliably and securely","connections"),("Network engineers configure routers and switches and diagnose faults that slow or break communication between systems","routers")),
U("Robotics Technician","Robotics",("A robotics technician builds tests and repairs robots used in factories hospitals warehouses and research laboratories","robots"),("Robotics technicians combine electronics mechanics and programming and must follow safety rules around moving machinery","electronics")),
],
"Engineering & Design": [
U("Electrical Engineer","Electrical engineer",("An electrical engineer designs circuits power systems and electronic devices that generate transmit and use electricity","electricity"),("Electrical engineers calculate loads and test designs against safety standards to prevent shocks fires and failures","loads")),
U("Mechanical Engineer","Mechanical engineer",("A mechanical engineer designs machines and mechanical systems such as engines pumps vehicles and heating equipment","machines"),("Mechanical engineers analyse forces heat and materials so parts are strong efficient and safe under stress","forces")),
U("Civil Engineer","Civil engineer",("A civil engineer designs and oversees infrastructure such as bridges roads dams water systems and buildings","infrastructure"),("Civil engineers study soil loads and environmental impact because public structures must last safely for decades","soil")),
U("Aerospace Engineer","Aerospace engineer",("An aerospace engineer designs aircraft spacecraft and missiles and tests how they perform in flight","aircraft"),("Aerospace engineers use aerodynamics propulsion and lightweight materials while meeting extremely strict safety requirements","aerodynamics")),
U("Chemical Engineer","Chemical engineer",("A chemical engineer designs industrial processes that turn raw materials into fuels medicines plastics and other products","processes"),("Chemical engineers control reactions temperature and pressure and must prevent hazardous leaks and environmental harm","reactions")),
U("Architect","Architect",("An architect designs buildings that are functional safe attractive and suited to their site and users","buildings"),("Architects produce drawings and specifications and must satisfy building codes planning rules and client budgets","drawings")),
],
"Skilled Trades": [
U("Electrician","Electrician",("An electrician installs and repairs wiring lighting and electrical equipment in homes businesses and factories","wiring"),("Electricians follow electrical codes test circuits and isolate power before work to avoid electrocution and fire","isolate")),
U("Plumber","Plumber",("A plumber installs and repairs pipes and fixtures that supply clean water and remove wastewater from buildings","pipes"),("Plumbers must prevent leaks and contamination and understand pressure drainage and local plumbing codes","drainage")),
U("Carpenter","Carpenter",("A carpenter measures cuts and joins wood and other materials to build structures furniture and fittings","wood"),("Carpenters read plans use power tools safely and check that joints are square level and strong","joints")),
U("Welder","Welder",("A welder joins metal parts by melting them together to build and repair structures vehicles and machinery","metal"),("Welders wear protective equipment and inspect welds because weak joints can fail under load","inspect")),
U("HVAC Technician","Heating, ventilation, and air conditioning",("An HVAC technician installs and services heating ventilation and air conditioning systems that control indoor climate","ventilation"),("HVAC technicians handle refrigerants and electrical controls and must test systems for efficiency and safety","refrigerants")),
U("Auto Mechanic","Auto mechanic",("An auto mechanic diagnoses and repairs faults in vehicle engines brakes steering and electrical systems","engines"),("Mechanics use diagnostic scanners and road tests and must ensure repaired vehicles are safe to drive","diagnostic")),
],
"Transport, Land & Research": [
U("Pilot","Pilot (aeronautics)",("A pilot operates aircraft and is responsible for safe takeoff navigation landing and the welfare of passengers","aircraft"),("Pilots complete extensive flight training medical checks and simulator practice for emergencies such as engine failure","simulator")),
U("Air Traffic Controller","Air traffic controller",("An air traffic controller directs aircraft on the ground and in the air to keep them safely separated","separated"),("Controllers use radar and radio communication and must make rapid decisions in crowded airspace and bad weather","radar")),
U("Farmer","Farmer",("A farmer grows crops and raises livestock to produce food fibre and other agricultural products","crops"),("Farmers manage soil water pests and seasons and bear risks from weather disease and changing market prices","seasons")),
U("Construction Manager","Construction management",("A construction manager plans and coordinates building projects so work finishes safely on time and within budget","budget"),("Construction managers schedule trades order materials and enforce site safety rules for every worker present","schedule")),
U("Surveyor","Surveying",("A surveyor measures land boundaries elevations and positions to produce accurate maps and guide construction","boundaries"),("Surveyors use GPS total stations and mathematics and their measurements can settle legal property disputes","measurements")),
U("Scientist (Researcher)","Scientist",("A scientist investigates the natural world through observation experiments and careful analysis of evidence","experiments"),("Scientists publish methods and results for peer review so other researchers can test and challenge their conclusions","peer")),
],
},
"Careers III: Business, Arts, Education & Services": {
"Education & Communication": [
U("Teacher","Teacher",("A teacher helps students learn knowledge and skills by planning lessons explaining ideas and assessing progress","lessons"),("Teachers manage classrooms adapt teaching to different learners and safeguard children in their care","classrooms")),
U("Professor","Professor",("A professor teaches university students and conducts advanced research in a specialised academic field","research"),("Professors publish findings supervise graduate students and are judged by teaching scholarship and service","publish")),
U("Principal (School Administrator)","Principal (education)",("A school principal leads a school by setting goals supporting teachers and ensuring students learn in safety","leads"),("Principals manage budgets staffing and discipline and answer to families governors and education authorities","budgets")),
U("Writer (Author)","Writer",("A writer creates books articles scripts or other texts that inform entertain or persuade readers","texts"),("Writers research revise and edit drafts and must respect copyright and avoid presenting fiction as fact","revise")),
U("Journalist","Journalist",("A journalist investigates and reports news so the public can understand events and hold power to account","news"),("Journalists verify sources seek responses from those criticised and correct errors openly when they occur","verify")),
U("Translator / Interpreter","Translator",("A translator converts written text between languages while preserving meaning tone and cultural nuance","languages"),("Interpreters render spoken language in real time and must stay accurate and neutral even in tense settings","neutral")),
],
"Arts & Media": [
U("Artist","Artist",("An artist creates visual works such as paintings sculpture or installations to express ideas and emotions","visual"),("Artists develop technique through practice and study and may exhibit sell or commission their original work","technique")),
U("Musician","Musician",("A musician performs or composes music using instruments voice and knowledge of rhythm melody and harmony","music"),("Musicians practise for years rehearse with others and protect their hearing during loud performances","rehearse")),
U("Actor","Actor",("An actor portrays characters in theatre film or television using voice movement and emotional expression","characters"),("Actors learn scripts take direction and research roles so performances feel truthful to an audience","scripts")),
U("Graphic Designer","Graphic designer",("A graphic designer combines typography images and layout to communicate messages in print and digital media","typography"),("Graphic designers work to client briefs use design software and check accessibility such as colour contrast","accessibility")),
U("Photographer","Photographer",("A photographer captures images with cameras to document events tell stories or create works of art","cameras"),("Photographers control light composition and timing and must respect consent and privacy when photographing people","composition")),
U("Filmmaker","Filmmaker",("A filmmaker directs or produces films by shaping story performance visuals and sound into a finished work","films"),("Filmmakers coordinate cast crew budgets and schedules and edit footage into a coherent final cut","footage")),
],
"Business & Finance": [
U("Accountant","Accountant",("An accountant records and analyses financial transactions and prepares accounts and tax returns for clients","financial"),("Accountants follow professional standards audit records and must not help conceal fraud or illegal activity","audit")),
U("Banker / Financial Advisor","Financial adviser",("A financial advisor helps clients plan saving investing borrowing and retirement according to their goals and risk tolerance","investing"),("Financial advisors must disclose fees conflicts of interest and the risks that investments can fall in value","fees")),
U("Marketer","Marketing",("A marketer researches customers and promotes products or services through advertising pricing and distribution choices","customers"),("Marketers measure campaign results and must avoid misleading claims about what a product can do","campaign")),
U("Entrepreneur (Business Owner)","Entrepreneur",("An entrepreneur starts and runs a business by spotting an opportunity and organising people money and resources","business"),("Entrepreneurs bear financial risk test ideas with real customers and must obey tax employment and safety laws","risk")),
U("Manager","Management",("A manager coordinates people and resources to achieve organisational goals efficiently and fairly","goals"),("Managers set priorities give feedback resolve conflicts and are accountable for results and team wellbeing","feedback")),
U("Salesperson","Salesperson",("A salesperson helps customers choose products or services and completes sales that meet their needs","sales"),("Salespeople must describe products honestly handle objections respectfully and record agreements accurately for customers","honestly")),
],
"Services, Food & Sport": [
U("Real Estate Agent","Real estate agent",("A real estate agent helps clients buy sell or rent property by marketing homes and negotiating deals","property"),("Real estate agents must disclose known defects follow licensing rules and handle client money transparently","licensing")),
U("Human Resources Specialist","Human resources",("A human resources specialist recruits trains and supports employees and helps organisations follow employment law","employees"),("HR specialists handle confidential personnel matters mediate disputes and promote fair treatment at work","confidential")),
U("Athlete / Coach","Coach (sport)",("An athlete trains and competes in sport while a coach develops players skills tactics fitness and teamwork","competes"),("Coaches plan training prevent injury through proper preparation and must put athlete welfare before winning","welfare")),
U("Chef","Chef",("A chef plans menus and prepares dishes leading a kitchen team to serve food of consistent quality","menus"),("Chefs enforce hygiene control allergens and manage stock so food is safe and waste is limited","allergens")),
U("Baker","Baker",("A baker makes bread cakes and pastries by mixing fermenting shaping and baking doughs and batters","bread"),("Bakers work to precise recipes and timings and must maintain cleanliness around flour eggs and dairy","recipes")),
U("Hairstylist / Barber","Hairdresser",("A hairstylist cuts colours and styles hair to suit each client appearance preferences and hair condition","hair"),("Hairstylists sanitise tools test chemicals safely and consult clients before treatments that cannot be undone","sanitise")),
],
},
}

COLLEGE_LEVELS = ["College: Associate Degree", "College: Bachelor Degree I",
                  "College: Bachelor Degree II", "College: Master Degree",
                  "College: PhD"]
CAREER_LEVELS = [k for k in CAREERS.keys()]
DEGREE_BY_LEVEL = {"College: Associate Degree": "Associate Degree",
                   "College: Bachelor Degree II": "Bachelor Degree",
                   "College: Master Degree": "Master Degree",
                   "College: PhD": "PhD (Doctorate)"}
for _src in (COLLEGE_STEM, COLLEGE_HUMANITIES, CAREERS):
    for _level, _subjects in _src.items():
        CURRICULUM.setdefault(_level, {}).update(_subjects)
# Keep canonical level order regardless of chunk authoring order.
CURRICULUM = {k: CURRICULUM[k] for k in
              K12_GRADES + COLLEGE_LEVELS + CAREER_LEVELS}
GRADES = list(CURRICULUM.keys())
STAGE_EXPECTED = {"newborn": "PreK", "infant": "PreK", "toddler": "PreK",
                  "child": "Grade 3", "teen": "Grade 9", "adult": "Graduated"}

# ---------------------------------------------------------------- state
def load_state():
    if STATE.exists():
        s = json.loads(STATE.read_text())
        if s.get("graduated") and not s.get("k12_graduated"):
            # K-12 finished at 100 on everything: record it forever,
            # then start college. Nothing is reset or lost.
            s["k12_graduated"] = True
            s["graduated"] = False
            s["grade_index"] = GRADES.index(COLLEGE_LEVELS[0])
            s.setdefault("degrees_earned", [])
            s["college_started"] = time.strftime("%Y-%m-%dT%H:%M:%S")
            save_state(s)
            log({"event": "college_enrollment",
                 "note": "K-12 graduated 139/139 at 100; enrolled in college",
                 "level": COLLEGE_LEVELS[0]})
        return s
    return {"grade_index": 0, "units": {}, "finals": {}, "graduated": False,
            "started": time.strftime("%Y-%m-%dT%H:%M:%S"), "lessons_done": 0,
            "quizzes_taken": 0, "retakes": 0}
def save_state(s): STATE.write_text(json.dumps(s, indent=1))
def log(entry):
    entry["t"] = time.strftime("%Y-%m-%dT%H:%M:%S")
    with open(LOG, "a") as f: f.write(json.dumps(entry) + "\n")

def life():
    sys.path.insert(0, str(ROOT))
    import life as L
    return L

def remember(facts, episode):
    """Learned facts -> lifetime semantic memory; episode -> episodic."""
    L = life()
    with L._life_lock():
        mem = L.LifetimeMemory()
        for f in facts: mem.learn_fact(f)
        mem.episode(episode, emotion=0.7)
        mem.save()
    try:  # whole lesson as a Supermemory document (facts auto-extracted)
        import supermemory
        supermemory.Supermemory().add(
            " ".join(facts), metadata={"type": "lesson", "episode": episode})
    except Exception:
        pass

_RECALL_MEM = {"key": None, "mem": None}
def _recall_memory():
    """One LifetimeMemory reused across a quiz/final, reloaded only
    when the memory file changes (remember() rewrites it). Building
    it per question re-read all of lifetime memory 68x per final."""
    L = life()
    try:
        st = L.MEMORY.stat(); key = (st.st_mtime_ns, st.st_size)
    except OSError:
        key = None
    if _RECALL_MEM["mem"] is None or _RECALL_MEM["key"] != key:
        _RECALL_MEM["mem"] = L.LifetimeMemory(); _RECALL_MEM["key"] = key
    return _RECALL_MEM["mem"]

def recall_answer(question):
    # Pass the whole question through: reducing it to [a-z0-9]+ words
    # here (and [a-z]+ in recall) used to strip the numbers out of
    # math questions, making them unanswerable from memory.
    # mem.recall is already hybrid (lifetime IDF + Supermemory
    # interleaved); a second Supermemory search here doubled the
    # cost of every question for no new sources.
    return _recall_memory().recall(question, k=16)

# ---------------------------------------------------------------- sources
def wiki_summary(topic):
    WIKI_CACHE.mkdir(exist_ok=True)
    key = hashlib.sha256(topic.encode()).hexdigest()[:16]
    cache = WIKI_CACHE / f"{key}.json"
    if cache.exists(): return json.loads(cache.read_text())
    try:
        url = "https://en.wikipedia.org/api/rest_v1/page/summary/" + urllib.parse.quote(topic.replace(" ", "_"))
        req = urllib.request.Request(url, headers={"User-Agent": "InfiniteCodeSchool/1.0 (learning)"})
        d = json.load(urllib.request.urlopen(req, timeout=10))
        out = {"title": d.get("title", topic), "extract": d.get("extract", "")[:1200],
               "url": d.get("content_urls", {}).get("desktop", {}).get("page", "")}
    except Exception as e:
        out = {"title": topic, "extract": "", "url": "", "error": type(e).__name__}
    cache.write_text(json.dumps(out))
    return out

SUBJECT_KEYWORDS = {
 "Math": "math number algebra geometry calculus fraction equation count",
 "ELA": "language word book story poem grammar reading writing letter",
 "Science": "science physics chemistry biology earth planet animal plant energy cell",
 "Social Studies": "history country government war map continent culture society",
 "Art": "art color paint draw music song artist",
 "Music": "music song rhythm melody instrument",
 "Health/PE": "health body exercise food disease doctor",
 "Computer Science": "computer code program software algorithm ai model data",
}
def index_brain():
    """Index Vision's brain facts by subject (counts + samples only;
    facts themselves stay in the brain file, sampled into lessons)."""
    if not BRAIN_FACTS.exists(): return {"error": "brain facts not found"}
    facts = json.loads(BRAIN_FACTS.read_text())
    counts = {s: 0 for s in SUBJECT_KEYWORDS}; samples = {s: [] for s in SUBJECT_KEYWORDS}
    for f in facts:
        text = (f.get("topic", "") + " " + " ".join(f.get("tags", []))).lower()
        for subj, kws in SUBJECT_KEYWORDS.items():
            if any(k in text for k in kws.split()):
                counts[subj] += 1
                if len(samples[subj]) < 3: samples[subj].append(f.get("text", "")[:160])
                break
    out = {"total_indexed": len(facts), "by_subject": counts, "samples": samples,
           "indexed_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "note": "coverage denominator = this curriculum + brain index; literal everything is not claimable"}
    BRAIN_INDEX.write_text(json.dumps(out, indent=1))
    return out

# ---------------------------------------------------------------- school
def unit_key(grade, subject, unit): return f"{grade}|{subject}|{unit}"

def quiz_for(facts):
    qs = []
    for fact, kw in facts:
        # Blank EVERY standalone occurrence of the answer: blanking only
        # the first left the answer visible later in the question for
        # facts like "Digital art is created ... using digital
        # technology." Boundary-aware so "A" does not blank inside words.
        pat = r"(?<![A-Za-z0-9])" + re.escape(kw) + r"(?![A-Za-z0-9])"
        q = re.sub(pat, "_____", fact, flags=re.I)
        if q == fact: q = fact + " Key word: _____"
        qs.append({"q": q, "a": kw, "fact": fact})
    return qs

def answer_in(answer, text):
    """Whole-token answer check: '5' must not match inside '50'/'15',
    and 'A' must not match inside another word."""
    pat = r"(?<![A-Za-z0-9])" + re.escape(answer) + r"(?![A-Za-z0-9])"
    return bool(re.search(pat, text, flags=re.I))

def take_quiz(questions):
    """He answers from his own lifetime memory recall. No peeking at
    the lesson: answers must come out of semantic memory."""
    results = []
    L = life()
    for item in questions:
        hits = recall_answer(item["q"])
        # The answer must come from a memory that is actually about
        # this question (shares at least half its tokens), not from
        # any recalled sentence that happens to contain a common
        # answer word like "the" or "5".
        q_tokens = L.LifetimeMemory._tokens(item["q"])
        need = max(1, (len(q_tokens) + 1) // 2)
        answered = any(answer_in(item["a"], h)
                       and len(q_tokens & L.LifetimeMemory._tokens(h)) >= need
                       for h in hits)
        results.append({**item, "correct": answered,
                        "recalled": hits[0][:120] if hits else None})
    score = round(100 * sum(r["correct"] for r in results) / max(1, len(results)))
    return score, results

def teach_unit(grade, subject, unit, remediate_facts=None):
    wiki = wiki_summary(unit["wiki"])
    facts = [f for f, _ in unit["facts"]]
    if remediate_facts: facts = remediate_facts
    remember(facts, f"school: {grade} {subject} lesson '{unit['unit']}'"
                    + (" (remediation)" if remediate_facts else ""))
    log({"event": "lesson", "grade": grade, "subject": subject, "unit": unit["unit"],
         "facts_taught": len(facts), "wiki": wiki["title"],
         "wiki_extract_chars": len(wiki["extract"]), "remediation": bool(remediate_facts)})
    return wiki

def run_unit(grade, subject, unit, state, pretest=True):
    """Pre-test (honest first score) -> teach -> quiz -> remediate/retake
    until 100. Returns final score (always 100 or raises after cap)."""
    key = unit_key(grade, subject, unit["unit"])
    rec = state["units"].get(key, {"attempts": [], "score": None})
    questions = quiz_for(unit["facts"])
    if pretest and not rec["attempts"]:
        score, _ = take_quiz(questions)
        rec["attempts"].append({"kind": "pretest", "score": score})
        state["quizzes_taken"] += 1
        log({"event": "quiz", "grade": grade, "subject": subject,
             "unit": unit["unit"], "kind": "pretest", "score": score})
    missed = None
    for round_ in range(1, 11):
        teach_unit(grade, subject, unit, remediate_facts=missed)
        state["lessons_done"] += 1
        score, results = take_quiz(questions)
        state["quizzes_taken"] += 1
        rec["attempts"].append({"kind": "quiz" if round_ == 1 else "retake",
                                "score": score})
        if round_ > 1: state["retakes"] += 1
        log({"event": "quiz", "grade": grade, "subject": subject,
             "unit": unit["unit"], "kind": rec["attempts"][-1]["kind"],
             "score": score, "pass_mark": PASS})
        if score == PASS:
            rec["score"] = PASS; break
        missed = [r["fact"] for r in results if not r["correct"]]
    else:
        # Persist the failed attempts before raising: otherwise the
        # record vanishes, the report card stays stale, and every
        # watchdog run restarts the same unit from a blank record.
        state["units"][key] = rec
        save_state(state); write_report(state)
        raise RuntimeError(f"could not reach 100 on {key} after remediation rounds")
    state["units"][key] = rec
    return rec

def grade_units(grade):
    return [(s, u) for s, units in CURRICULUM[grade].items() for u in units]

def grade_complete(grade, state):
    return all(state["units"].get(unit_key(grade, s, u["unit"]), {}).get("score") == PASS
               for s, u in grade_units(grade))

def final_exam(grade, state):
    """Final = every fact in the grade, one exam. 100 or retake."""
    facts = [f for _, u in grade_units(grade) for f in u["facts"]]
    for round_ in range(1, 11):
        score, results = take_quiz(quiz_for(facts))
        state["quizzes_taken"] += 1
        log({"event": "final_exam", "grade": grade, "score": score,
             "round": round_, "pass_mark": PASS})
        if score == PASS:
            state["finals"][grade] = PASS; return PASS
        missed = [r["fact"] for r in results if not r["correct"]]
        remember(missed, f"school: {grade} final exam remediation")
        state["retakes"] += 1
    save_state(state); write_report(state)
    raise RuntimeError(f"final exam {grade} not at 100")

def promote_if_perfect(state):
    """THE LAW: promotion only when 100 on everything in the grade."""
    grade = GRADES[state["grade_index"]]
    if grade_complete(grade, state) and state["finals"].get(grade) == PASS:
        log({"event": "promotion", "from": grade,
             "to": GRADES[state["grade_index"] + 1] if state["grade_index"] + 1 < len(GRADES) else "Graduated",
             "rule": "100 on everything"})
        remember([f"I passed {grade} with 100 on everything and was promoted."],
                 f"school: promoted from {grade} with perfect scores")
        if grade in DEGREE_BY_LEVEL:
            degree = DEGREE_BY_LEVEL[grade]
            state.setdefault("degrees_earned", [])
            if degree not in state["degrees_earned"]:
                state["degrees_earned"].append(degree)
            log({"event": "degree_conferred", "degree": degree,
                 "level": grade, "rule": "100 on everything"})
            remember([f"I earned my {degree} with 100 on everything."],
                     f"school: {degree} conferred")
        if state["grade_index"] + 1 >= len(GRADES):
            state["graduated"] = True
            state["career_graduated"] = True
            log({"event": "career_graduation",
                 "rule": "100 on every career unit and final"})
        else:
            state["grade_index"] += 1
        return True
    return False

def school_day(max_units=4):
    """One school day: next units in his current grade, each to 100,
    final exam + promotion when the grade is perfect. File-locked so
    the watchdog and a manual run cannot double-count units/finals."""
    import fcntl
    with open(ROOT / ".school.lock", "w") as _lf:
        fcntl.flock(_lf, fcntl.LOCK_EX)
        return _school_day_locked(max_units)

def _school_day_locked(max_units=4):
    state = load_state(); done = []
    if state["graduated"]: return {"graduated": True}
    grade = GRADES[state["grade_index"]]
    for subject, unit in grade_units(grade):
        if len(done) >= max_units: break
        if state["units"].get(unit_key(grade, subject, unit["unit"]), {}).get("score") == PASS:
            continue
        rec = run_unit(grade, subject, unit, state)
        done.append({"subject": subject, "unit": unit["unit"],
                     "attempts": rec["attempts"], "score": rec["score"]})
        save_state(state)
    promoted = False
    if grade_complete(grade, state):
        final_exam(grade, state); promoted = promote_if_perfect(state)
        save_state(state)
    write_report(state)
    return {"grade": grade, "units_completed": done, "promoted": promoted,
            "now_in": "Graduated" if state["graduated"] else GRADES[state["grade_index"]]}

def progress(state=None):
    state = state or load_state()
    total_units = sum(len(grade_units(g)) for g in GRADES)
    perfect = sum(1 for v in state["units"].values() if v.get("score") == PASS)
    by_subject = {}
    for g in GRADES:
        for s, u in grade_units(g):
            by_subject.setdefault(s, [0, 0]); by_subject[s][1] += 1
            if state["units"].get(unit_key(g, s, u["unit"]), {}).get("score") == PASS:
                by_subject[s][0] += 1
    return {"current_grade": "Graduated" if state["graduated"] else GRADES[state["grade_index"]],
            "units_perfect": perfect, "units_total": total_units,
            "curriculum_coverage_pct": round(100 * perfect / total_units, 2),
            "by_subject": {s: {"perfect": a, "total": b,
                               "pct": round(100 * a / b, 1)} for s, (a, b) in by_subject.items()},
            "finals_perfect": [g for g, v in state["finals"].items() if v == PASS],
            "lessons_done": state["lessons_done"], "quizzes_taken": state["quizzes_taken"],
            "retakes": state["retakes"],
            "k12_graduated": bool(state.get("k12_graduated")),
            "k12_units_perfect": sum(1 for g in K12_GRADES for s, u in grade_units(g)
                if state["units"].get(unit_key(g, s, u["unit"]), {}).get("score") == PASS),
            "k12_units_total": sum(len(grade_units(g)) for g in K12_GRADES),
            "college_units_perfect": sum(1 for g in COLLEGE_LEVELS for s, u in grade_units(g)
                if state["units"].get(unit_key(g, s, u["unit"]), {}).get("score") == PASS),
            "college_units_total": sum(len(grade_units(g)) for g in COLLEGE_LEVELS),
            "career_units_perfect": sum(1 for g in CAREER_LEVELS for s, u in grade_units(g)
                if state["units"].get(unit_key(g, s, u["unit"]), {}).get("score") == PASS),
            "career_units_total": sum(len(grade_units(g)) for g in CAREER_LEVELS),
            "degrees_earned": state.get("degrees_earned", []),
            "career_graduated": bool(state.get("career_graduated")),
            "honest_note": "100% = every unit+final in this K-12 + college + careers "
                           "curriculum at 100. Literal everything humans know has no "
                           "finish line; coverage is tracked, never faked."}

def write_report(state=None):
    state = state or load_state(); p = progress(state)
    L = life(); stage = L.assess()
    lines = ["# Infinite Intelligence — Report Card", "",
             f"Life stage: **{stage['stage']}** (generation {stage['generation']}) · "
             f"Expected grade for stage: {STAGE_EXPECTED.get(stage['stage'])} · "
             f"Actual grade: **{p['current_grade']}**",
             f"Promotion rule: **100 on everything, retake until perfect, no exceptions.**",
             f"Curriculum coverage: {p['units_perfect']}/{p['units_total']} units perfect "
             f"({p['curriculum_coverage_pct']}%) · lessons {p['lessons_done']} · "
             f"quizzes {p['quizzes_taken']} · retakes {p['retakes']}",
             f"K-12: {p['k12_units_perfect']}/{p['k12_units_total']} perfect"
             + (" 🎓 GRADUATED" if p["k12_graduated"] else "")
             + f" · College: {p['college_units_perfect']}/{p['college_units_total']} perfect"
             + f" · Careers: {p['career_units_perfect']}/{p['career_units_total']} perfect"
             + (" 🎓 CAREER GRADUATED" if p["career_graduated"] else ""),
             "Degrees earned: " + (", ".join(p["degrees_earned"]) or "none yet")
             + " (each conferred only at 100 on everything)", ""]
    for grade in GRADES:
        tag = ""
        if state["finals"].get(grade) == PASS:
            tag = " ✅ FINAL 100 — PROMOTED"
            if grade in DEGREE_BY_LEVEL:
                tag = f" 🎓 {DEGREE_BY_LEVEL[grade].upper()} CONFERRED — FINAL 100"
            elif grade in CAREER_LEVELS:
                tag = " ✅ FINAL 100 — CAREER LEVEL COMPLETE"
        lines.append(f"## {grade}" + tag)
        for subject, units in CURRICULUM[grade].items():
            for u in units:
                rec = state["units"].get(unit_key(grade, subject, u["unit"]))
                if rec:
                    att = " → ".join(str(a["score"]) for a in rec["attempts"])
                    lines.append(f"- {subject} · {u['unit']}: attempts {att} · **{rec['score']}**")
                else:
                    lines.append(f"- {subject} · {u['unit']}: not yet taken")
        lines.append("")
    lines.append(p["honest_note"])
    REPORT_MD.write_text("\n".join(lines))
    return str(REPORT_MD)

DAILY_SCHEDULE = [
 ("08:00", "Morning review: yesterday's facts recalled from memory (spaced repetition)"),
 ("09:00", "Math lesson + quiz to 100"),
 ("10:00", "ELA lesson + quiz to 100"),
 ("11:00", "Science lesson + quiz to 100 (Wikipedia deep-dive)"),
 ("12:00", "Lunch + play (body needs, life.py)"),
 ("13:00", "Social Studies lesson + quiz to 100"),
 ("14:00", "Art / Music / Health-PE / Computer Science rotation + quiz to 100"),
 ("15:00", "Brain-facts study: sampled Vision brain facts by subject"),
 ("16:00", "Retakes: anything not yet 100 is remediated and retaken"),
 ("20:00", "Reading: Wikipedia topic of his choosing, logged"),
 ("21:30", "Sleep: dreams consolidate the day's learning into semantic memory"),
]

if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "status"
    if cmd == "index-brain": print(json.dumps(index_brain(), indent=1)[:2000])
    elif cmd == "day":
        n = int(sys.argv[2]) if len(sys.argv) > 2 else 4
        print(json.dumps(school_day(n), indent=1))
    elif cmd == "progress": print(json.dumps(progress(), indent=1))
    elif cmd == "report": print(write_report())
    elif cmd == "today":
        for t, what in DAILY_SCHEDULE: print(t, what)
    elif cmd == "wiki": print(json.dumps(wiki_summary(" ".join(sys.argv[2:])), indent=1))
    elif cmd == "curriculum":
        for g in GRADES:
            print(g, {s: [u["unit"] for u in us] for s, us in CURRICULUM[g].items()})
    else:
        p = progress(); print(json.dumps(p, indent=1))
