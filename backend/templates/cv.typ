#set page(paper: "a4", margin: (x: 1.6cm, top: 1.3cm, bottom: 1.3cm))
#set text(font: ("Liberation Sans", "Arial", "DejaVu Sans", "Libertinus Serif"), size: 8.8pt, lang: "fr", hyphenate: false)
#set par(justify: true, leading: 0.52em)

#let brand = rgb("#1a365d")
#let muted = luma(90)

#let section(title) = {
  v(0.65em)
  text(fill: brand, weight: "bold", size: 9.3pt)[#upper(title)]
  v(-0.35em)
  line(length: 100%, stroke: 0.5pt + brand)
  v(0.3em)
}

// En-tête
#align(center)[
  #text(size: 15pt, weight: "bold")[MICIPSSA DJAROUN] \
  #v(0.15em)
  #text(size: 10pt, weight: "medium", fill: brand)[{{TITRE_CV}}] \
  #v(0.25em)
  #text(size: 8pt, fill: muted)[
    Lille, France #h(0.4em) | #h(0.4em) Mobilité : France entière #h(0.4em) | #h(0.4em) 07 81 69 14 54 #h(0.4em) | #h(0.4em) micipssa.djaroun\@student.junia.com #h(0.4em) | #h(0.4em) #link("https://linkedin.com/in/Micipssa")[linkedin.com/in/Micipssa] #h(0.4em) | #h(0.4em) Permis B
  ]
]

#section("Profil")
{{ACCROCHE}}

#section("Compétences techniques")
- *Langages & Frameworks :* {{COMP_LANGAGES}}
- *IA & Machine Learning :* {{COMP_IA}}
- *Data Engineering & Cloud :* {{COMP_DATA_ENG}}
- *Analyse, Outils & DevOps :* {{COMP_OUTILS}}

#section("Expériences professionnelles")

#grid(
  columns: (1fr, auto),
  [*Stagiaire Ingénieur Data & IA* — AIRC Lab, Vietnam National University],
  text(fill: muted)[Hanoï, Vietnam | 05/2026 – 08/2026]
)
#v(0.15em)
{{EXP_AIRC}}

#v(0.35em)
#grid(
  columns: (1fr, auto),
  [*Mobilité internationale & Analyse de données* — Gorgonia Apartments],
  text(fill: muted)[Vérunic, Croatie | 07/2025 – 09/2025]
)
#v(0.15em)
{{EXP_GORGONIA}}

#section("Projets techniques majeurs")

#grid(
  columns: (1fr, auto),
  [*Modélisation prédictive & Score de fragilité* — En collaboration avec le CHU de Lille],
  text(fill: muted)[Lille, France]
)
#v(0.1em)
{{PROJET_CHU}}

#v(0.3em)
#grid(
  columns: (1fr, auto),
  [*Générateur de notices sur mesure* — Projet client Archimeuble],
  text(fill: muted)[Projet industriel | 2026]
)
#v(0.1em)
{{PROJET_ARCHIMEUBLE}}

#v(0.3em)
#grid(
  columns: (1fr, auto),
  [*BI prédictive pour la gestion de trésorerie bancaire* — Étude & Modélisation],
  text(fill: muted)[Projet d'ingénierie]
)
#v(0.1em)
{{PROJET_BANQUE}}

#section("Formation")

#grid(
  columns: (1fr, auto),
  [*Diplôme d'Ingénieur, spécialisation Big Data & IA* — JUNIA ISEN],
  text(fill: muted)[Lille | 2024 – 2027]
)
#text(size: 8.2pt, fill: luma(60))[Machine Learning, Data Engineering, NoSQL, architectures distribuées, gestion de projet agile.]

#v(0.35em)
#grid(
  columns: (1fr, auto),
  [*Classe préparatoire aux grandes écoles (CPGE MPSI)* — Lycée Ozanam],
  text(fill: muted)[Lille | 2021 – 2024]
)
#text(size: 8.2pt, fill: luma(60))[Formation intensive en mathématiques avancées, physique, sciences de l'ingénieur, Python et SQL.]

#section("Langues & Engagements personnels")
- *Langues :* Français (maternelle), Anglais (C1 — courant), Allemand (B1).
- *Activités :* Théâtre (représentation au Théâtre du Nord), E-commerce, Natation (5 ans), Football (7 ans).
