# WWC Individual Study Table - Comprehensive Guide

## Overview

The **WWC (What Works Clearinghouse) Individual Study Table** is a comprehensive dataset containing 18,390 educational research studies reviewed by the Institute of Education Sciences. This dataset provides detailed metadata about each study, including study quality ratings, demographics, geographic locations, and intervention types.

## Dataset Structure

The dataset consists of 3 files:

### 1. **Studies.csv** (Main Dataset)
- **18,390 studies** across 143 columns
- Each row = one study review
- Most columns are binary indicators (wide format)

### 2. **ReviewsDictionary.csv** (Data Dictionary)
- 146 field definitions
- Explains what each column in Studies.csv means
- Essential reference for understanding the data

### 3. **Findings.csv** (Currently Empty)
- Would contain actual research findings/effect sizes
- Links to Studies.csv via ReviewID
- Schema includes: Effect_Size_WWC, Outcome_Measure, p_Value, etc.

## Understanding Studies.csv

### Column Categories (143 total)

#### Core Identifiers (5 columns)
- `ReviewID` - Unique WWC review identifier
- `StudyID` - Unique study identifier
- `ProductID` - Product/intervention identifier
- `interventionID` - Alternative intervention ID
- `ERICId` - ERIC database identifier

#### Study Metadata (4 columns)
- `Citation` - Full academic citation
- `Publication` - Journal/publication name
- `Publication_Date` - Year published
- `Study_Page_URL` - Link to WWC study page

#### Review Information (6 columns)
- `Protocol` - Subject area (e.g., "Beginning Reading", "Adolescent Literacy")
- `Protocol_Version` - Version number
- `Standards_Version` - WWC standards handbook version used
- `Purpose_of_Review` - Why WWC reviewed this study
- `ReviewedDate` - When WWC completed the review
- `Posting_Date` - When published to WWC website

#### Study Quality Assessment (4 columns)
- `Study_Design` - Type of research design (RCT, Quasi-Experimental, etc.)
- `Study_Rating` - WWC quality rating (see ratings below)
- `Rating_Reason` - Explanation for the rating
- `Ineligibility_Reason` - Why study was deemed ineligible

#### Intervention Details (2 columns)
- `Intervention_Name` - Name of educational intervention tested
- `Product_Name` - Commercial product name (if applicable)

#### Grade Levels (15 binary columns)
Binary indicators for each grade level the study covered:
- `Grade_PS` - Preschool
- `Grade_PK` - Pre-kindergarten
- `Grade_K` - Kindergarten
- `Grade_1` through `Grade_12` - Individual grade levels

#### Geographic Coverage (55 binary columns)
- Individual state columns: `Region_State_California`, `Region_State_Texas`, etc.
- Regional groupings: `Region_State_Northeast`, `Region_State_South`, etc.

#### Demographics (6 binary columns)
- `Demographics_of_Study_Sample_English_language_learners`
- `Demographics_of_Study_Sample_Free_or_reduced_price_lunch`
- `Demographics_of_Study_Sample_International`
- `Demographics_of_Study_Sample_Students_with_disabilities`
- `Demographics_of_Study_Sample_Minority`
- `Demographics_of_Study_Sample_Non_minority`

#### Race/Ethnicity (8 binary columns)
- `Ethnicity_Hispanic`, `Ethnicity_Not_Hispanic`
- `Race_Asian`, `Race_Black`, `Race_Native_American`, `Race_Other`, `Race_Pacific_Islander`, `Race_White`

#### Gender (2 binary columns)
- `Gender_Female`, `Gender_Male`

#### School Settings (7 binary columns)
- School types: `School_type_Charter`, `School_type_Parochial`, `School_type_Private`, `School_type_Public`
- Urbanicity: `Urbanicity_Rural`, `Urbanicity_Suburban`, `Urbanicity_Urban`

#### Program Types (6 binary columns)
- `Program_Type_Curriculum` - Full curriculum programs
- `Program_Type_Policy` - Policy interventions
- `Program_Type_Practice` - Teaching practices
- `Program_Type_School_level` - Schoolwide programs
- `Program_Type_Supplement` - Supplemental programs
- `Program_Type_Teacher_level` - Teacher-focused interventions

#### Delivery Methods (4 binary columns)
- `Delivery_Method_Individual` - One-on-one instruction
- `Delivery_Method_School` - School-level implementation
- `Delivery_Method_Small_Group` - Small group instruction
- `Delivery_Method_Whole_Class` - Whole class instruction

#### Class Types (2 binary columns)
- `Class_type_General` - General education classes
- `Class_type_Inclusion` - Inclusion classes

#### Topic Areas (12 binary columns)
- `Topic_STEM` - Science, Technology, Engineering, Math
- `Topic_Literacy` - Reading and writing
- `Topic_Early_Childhood` - Early childhood education
- `Topic_K_to_12th_Grade` - K-12 education
- `Topic_Postsecondary` - College/university
- `Topic_ELL` - English Language Learners
- `Topic_SWD` - Students With Disabilities
- `Topic_High_School_Completion` - Dropout prevention/graduation
- `Topic_Teachers_And_School_Leaders` - Educator development
- `Topic_Social_Emotional_Learning_And_Behavior` - SEL and behavior
- `Topic_College_Readiness_And_Completion` - College prep
- `Topic_School_Choice` - School choice programs

#### Disabilities (2 binary columns)
- `Disability_Autism_spectrum_disorder`
- `Disability_Individualized_Education_Plan__IEP_`

#### Other Metadata (3 columns)
- `Multisite` - Whether study was conducted at multiple sites
- `School_setting_Student_Count` - Number of students
- `US_Region_U_S__Region` - US regional designation

## Study Ratings Breakdown

| Rating | Count | Percentage | Meaning |
|--------|-------|------------|---------|
| Ineligible for review | 10,143 | 55.2% | Does not meet basic criteria for WWC review |
| Does not meet WWC standards | 2,681 | 14.6% | Reviewed but has fatal methodological flaws |
| Not rated | 1,743 | 9.5% | Not yet rated or rating not applicable |
| Additional source not reviewed | 1,537 | 8.4% | Additional publication of already-reviewed study |
| **Meets WWC standards without reservations** | **1,475** | **8.0%** | **High-quality evidence** |
| **Meets WWC standards with reservations** | **806** | **4.4%** | **Acceptable evidence with some concerns** |
| Review in progress | 5 | <0.1% | Currently being reviewed |

**Key Insight:** Only 2,281 studies (12.4%) meet WWC evidence standards!

## Study Design Distribution

| Design Type | Count | Notes |
|-------------|-------|-------|
| Randomized Controlled Trial (RCT) | 2,074 | Gold standard for causal inference |
| Quasi-Experimental Design (QED) | 1,563 | Comparison groups without randomization |
| Pretest-posttest | 367 | Before/after comparisons |
| Single Case Design (SCD) | 194 | Individual student case studies |
| Other design | 166 | Various other methodologies |
| Meta-analysis | 105 | Synthesis of multiple studies |
| Regression Discontinuity | 23 | Cutoff-based assignment |

## Top Subject Areas (Protocols)

1. **Adolescent Literacy** - 2,424 studies
2. **Beginning Reading** - 2,351 studies
3. **Study Review Protocol** - 1,972 studies (general reviews)
4. **Secondary Mathematics** - 1,326 studies
5. **Early Childhood Education for Children with Disabilities** - 792 studies
6. **Students with a Specific Learning Disability** - 781 studies
7. **Single Study Review** - 694 studies
8. **Children Identified With Or At Risk For An Emotional Disturbance** - 576 studies
9. **Primary Mathematics** - 563 studies
10. **Teacher Training, Evaluation, and Compensation** - 500 studies

## Topic Coverage

| Topic | Studies |
|-------|---------|
| K to 12th Grade | 12,691 |
| Literacy | 6,127 |
| STEM | 3,816 |
| SWD (Students With Disabilities) | 2,565 |
| Social Emotional Learning & Behavior | 2,111 |
| Early Childhood | 1,352 |
| Postsecondary | 1,258 |
| High School Completion | 1,178 |
| Teachers & School Leaders | 682 |
| ELL (English Language Learners) | 481 |

## Geographic Distribution (Top 10 States)

1. California - 211 studies
2. Texas - 200 studies
3. New York - 153 studies
4. Florida - 125 studies
5. Pennsylvania - 97 studies
6. North Carolina - 83 studies
7. Tennessee - 77 studies
8. Illinois - 76 studies
9. Massachusetts - 76 studies
10. Ohio - 65 studies

## Data Format: Wide vs. Long

This dataset uses a **WIDE FORMAT**:
- Each row = one study
- Each characteristic gets its own column
- Binary columns indicate presence (has value) or absence (empty/null)

Example: A study conducted in California with 3rd graders would have:
- `Region_State_California`: (some value)
- `Grade_3`: (some value)
- All other state/grade columns: empty

## How to Use This Data

### Common Analysis Tasks

1. **Find high-quality studies on a topic:**
   ```python
   df[(df['Study_Rating'] == 'Meets WWC standards without reservations') &
      (df['Topic_Literacy'].notna())]
   ```

2. **Studies by geographic region:**
   ```python
   df[df['Region_State_California'].notna()]
   ```

3. **Studies for specific grade levels:**
   ```python
   df[df['Grade_3'].notna() | df['Grade_4'].notna()]
   ```

4. **RCTs in mathematics:**
   ```python
   df[(df['Study_Design'] == 'Randomized Controlled Trial') &
      (df['Topic_STEM'].notna())]
   ```

### Linking to Other Tables

Use these ID columns to join with other WWC datasets:
- `ReviewID` - Links to Findings.csv (research outcomes)
- `StudyID` - Links to WWC study pages
- `interventionID` - Links to intervention databases
- `ERICId` - Links to ERIC database records

### Accessing Individual Studies

Each study has a `Study_Page_URL` pointing to the full WWC review at:
```
https://ies.ed.gov/ncee/wwc{Study_Page_URL}
```

Example: `/Study/9661` becomes `https://ies.ed.gov/ncee/wwc/Study/9661`

## Important Caveats

1. **Findings.csv is empty** - Your current dataset doesn't include the actual research findings (effect sizes, outcomes). You only have study metadata.

2. **Binary columns** - Many columns appear to be binary indicators. The exact encoding isn't documented, but typically:
   - Presence of value = characteristic applies
   - Empty/null = characteristic doesn't apply

3. **Multiple topics** - Studies can belong to multiple topics, grades, states, etc. This is NOT mutually exclusive.

4. **Missing data** - Many studies lack geographic, demographic, or other details.

5. **Study quality varies widely** - Only 12.4% meet WWC evidence standards.

## Next Steps

1. **Explore specific research questions** using the analysis script
2. **Download actual findings data** from WWC if you need effect sizes
3. **Cross-reference with ERIC** using ERICId for full study texts
4. **Filter by study quality** to focus on rigorous evidence

## Resources

- **WWC Website:** https://ies.ed.gov/ncee/wwc/
- **WWC Standards:** Information about how studies are rated
- **Individual Study Pages:** Use Study_Page_URL to access full reviews
- **Data Dictionary:** ReviewsDictionary.csv explains all fields

---

**Generated by:** WWC Data Analysis Script
**Dataset:** WWC Individual Study Table (18,390 studies, 143 variables)
**Date:** 2026-01-06
