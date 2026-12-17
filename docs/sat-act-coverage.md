# SAT Math and ACT Math coverage

Solveki's two test-prep courses, **SAT Math** (77 topics) and **ACT Math**
(92 topics), add no topics of their own. Every topic in them already belongs
to a school course (Grade 5 to Pre-Calculus), and a topic can belong to
several courses. So a student's progress on a topic is shared: practicing
"Factoring Quadratic" from SAT Math schedules the same SM-2 review as
practicing it from Algebra I.

The topic lists are `COURSE_UNITS["SAT Math"]` and `COURSE_UNITS["ACT Math"]`
in [backend/myapp/diagnostic_config.py](../backend/myapp/diagnostic_config.py),
grouped into the exams' content domains. `seed_courses` reads them from there.

## Units

| SAT Math (digital SAT) | Topics | ACT Math | Topics |
|---|---|---|---|
| Algebra | 13 | Integrating Essential Skills | 12 |
| Advanced Math | 25 | Number & Quantity | 9 |
| Problem-Solving and Data Analysis | 15 | Algebra | 18 |
| Geometry and Trigonometry | 24 | Functions | 17 |
| | | Geometry | 27 |
| | | Statistics & Probability | 9 |

The two courses share most of their algebra, geometry and data topics. On top
of the SAT topics, ACT Math covers complex numbers, vectors, logarithms,
sequences and series, the unit circle, the laws of sines and cosines, trig
identities, conic equations, and counting (permutations and combinations). The
digital SAT covers none of these, so SAT Math leaves them out.

## Left out on purpose

These existing topics match an exam's content, but their generator asks for
something the exam doesn't:

- **Margin of Error**, **Sample Proportion Confidence Interval**: ask for the
  formula's value. Both exams only ask students to interpret a margin of error.
- **Least-Squares Regression Line**: a by-hand fit. The SAT asks about a line
  of best fit you're given, which **Residual of a Regression Model** covers.
- **Mean, Standard Deviation and Variance**: computes a variance. The SAT only
  compares spreads.

## Exam content with no generator yet

Ideas for new generators, roughly by how often the exam asks for them:

- **Interpreting a linear model in context** (SAT, ACT): what the slope or the
  y-intercept means, such as "the cost per hour". This could be a dropdown
  answer.
- **A linear and a quadratic equation as a system** (SAT): the number of
  intersections, or the solutions.
- **Trig ratios of complementary angles** (SAT): sin x° = cos(90° − x°).
- **Comparing spread** (SAT): which data set has the larger standard deviation
  or range. A dropdown answer.
- **Generalizing from a sample, and study design** (SAT): what a random sample
  supports, and observational study vs. experiment. A dropdown answer.
- **Matrices** (ACT): adding, scaling and multiplying, and determinants.
  Solveki removed its matrix topics on purpose (migration
  `0032_delete_matrix_topics`), so whether to bring them back is a product
  decision.

Both exams also put many questions on a graph, table or scatterplot. Solveki's
cards are text only, so these topics state the data in words or as a table.
