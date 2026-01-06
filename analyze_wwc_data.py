#!/usr/bin/env python3
"""
WWC Individual Study Table Data Analyzer

This script helps understand the complex WWC (What Works Clearinghouse) dataset,
particularly the Studies.csv file which contains detailed information about
educational intervention studies.
"""

import csv
import pandas as pd
from collections import Counter

# Read Studies.csv
print("=" * 80)
print("WWC INDIVIDUAL STUDY TABLE - DATA ANALYSIS")
print("=" * 80)
print()

studies_df = pd.read_csv('wwc individual study table/Studies.csv')

print(f"📊 DATASET OVERVIEW")
print(f"   Total studies: {len(studies_df):,}")
print(f"   Total columns: {len(studies_df.columns)}")
print()

# Study ratings breakdown
print(f"📈 STUDY RATINGS DISTRIBUTION")
study_ratings = studies_df['Study_Rating'].value_counts()
for rating, count in study_ratings.items():
    print(f"   {rating}: {count:,} studies")
print()

# Study designs
print(f"🔬 STUDY DESIGN TYPES")
study_designs = studies_df['Study_Design'].value_counts()
for design, count in study_designs.items():
    print(f"   {design}: {count:,} studies")
print()

# Protocols (topic areas)
print(f"📚 TOP 10 PROTOCOLS (Subject Areas)")
protocols = studies_df['Protocol'].value_counts().head(10)
for i, (protocol, count) in enumerate(protocols.items(), 1):
    print(f"   {i:2}. {protocol}: {count:,} studies")
print()

# Grade levels (count non-empty values)
print(f"🎓 GRADE LEVEL COVERAGE")
grade_cols = [col for col in studies_df.columns if col.startswith('Grade_')]
grade_counts = {}
for col in grade_cols:
    grade_name = col.replace('Grade_', '')
    count = studies_df[col].notna().sum()
    if count > 0:
        grade_counts[grade_name] = count

# Sort by typical grade order
grade_order = ['PS', 'PK', 'K', '1', '2', '3', '4', '5', '6', '7', '8', '9', '10', '11', '12']
for grade in grade_order:
    if grade in grade_counts:
        print(f"   Grade {grade:2}: {grade_counts[grade]:,} studies")
print()

# Geographic distribution (states with most studies)
print(f"🗺️  TOP 10 STATES BY STUDY COUNT")
state_cols = [col for col in studies_df.columns if col.startswith('Region_State_')
              and col not in ['Region_State_Midwest', 'Region_State_Northeast',
                            'Region_State_South', 'Region_State_West']]
state_counts = {}
for col in state_cols:
    state_name = col.replace('Region_State_', '').replace('_', ' ')
    count = studies_df[col].notna().sum()
    if count > 0:
        state_counts[state_name] = count

sorted_states = sorted(state_counts.items(), key=lambda x: x[1], reverse=True)[:10]
for i, (state, count) in enumerate(sorted_states, 1):
    print(f"   {i:2}. {state}: {count:,} studies")
print()

# Topics
print(f"📖 TOPIC AREAS")
topic_cols = [col for col in studies_df.columns if col.startswith('Topic_')]
for col in topic_cols:
    topic_name = col.replace('Topic_', '').replace('_', ' ')
    count = studies_df[col].notna().sum()
    if count > 0:
        print(f"   {topic_name}: {count:,} studies")
print()

# Demographics
print(f"👥 DEMOGRAPHIC INDICATORS")
demo_cols = [col for col in studies_df.columns if col.startswith('Demographics_of_Study_Sample_')]
for col in demo_cols:
    demo_name = col.replace('Demographics_of_Study_Sample_', '').replace('_', ' ')
    count = studies_df[col].notna().sum()
    if count > 0:
        print(f"   {demo_name}: {count:,} studies")
print()

# Program types
print(f"🎯 PROGRAM TYPES")
program_cols = [col for col in studies_df.columns if col.startswith('Program_Type_')]
for col in program_cols:
    program_name = col.replace('Program_Type_', '').replace('_', ' ')
    count = studies_df[col].notna().sum()
    if count > 0:
        print(f"   {program_name}: {count:,} studies")
print()

# Show example study
print(f"📄 EXAMPLE STUDY RECORD")
print("=" * 80)
example = studies_df.iloc[0]
important_fields = [
    'StudyID', 'Citation', 'Intervention_Name', 'Study_Design',
    'Study_Rating', 'Protocol', 'Publication_Date'
]
for field in important_fields:
    value = example[field]
    if pd.notna(value):
        print(f"{field}: {value}")
print()

# Data dictionary
print(f"📖 UNDERSTANDING THE DATA DICTIONARY")
print("=" * 80)
dict_df = pd.read_csv('wwc individual study table/ReviewsDictionary.csv')
print(f"The ReviewsDictionary.csv contains {len(dict_df)} field definitions.")
print()
print("Key fields explained:")
for idx, row in dict_df.head(15).iterrows():
    print(f"  • {row['Field']}: {row['Description']}")
print()

print("=" * 80)
print("COLUMN CATEGORIES IN STUDIES.CSV")
print("=" * 80)
print()

# Categorize columns
categories = {
    'Identifiers': ['ReviewID', 'StudyID', 'ProductID', 'interventionID', 'ERICId'],
    'Study Metadata': ['Citation', 'Publication', 'Publication_Date', 'Study_Page_URL'],
    'Review Info': ['Protocol', 'Protocol_Version', 'Standards_Version', 'Purpose_of_Review', 'ReviewedDate', 'Posting_Date'],
    'Study Quality': ['Study_Design', 'Study_Rating', 'Rating_Reason', 'Ineligibility_Reason'],
    'Intervention Info': ['Intervention_Name', 'Product_Name'],
    'Grade Levels': [col for col in studies_df.columns if col.startswith('Grade_')],
    'Geographic (States)': [col for col in studies_df.columns if col.startswith('Region_State_')],
    'Demographics': [col for col in studies_df.columns if col.startswith('Demographics_of_Study_Sample_')],
    'Race/Ethnicity': [col for col in studies_df.columns if col.startswith('Ethnicity_') or col.startswith('Race_')],
    'Gender': [col for col in studies_df.columns if col.startswith('Gender_')],
    'School Settings': [col for col in studies_df.columns if col.startswith('School_type_') or col.startswith('Urbanicity_')],
    'Program Types': [col for col in studies_df.columns if col.startswith('Program_Type_')],
    'Delivery Methods': [col for col in studies_df.columns if col.startswith('Delivery_Method_')],
    'Class Types': [col for col in studies_df.columns if col.startswith('Class_type_')],
    'Topics': [col for col in studies_df.columns if col.startswith('Topic_')],
    'Disabilities': [col for col in studies_df.columns if col.startswith('Disability_')],
    'Other': ['Multisite', 'School_setting_Student_Count', 'US_Region_U_S__Region']
}

for category, cols in categories.items():
    matching_cols = [c for c in cols if c in studies_df.columns]
    print(f"{category}: {len(matching_cols)} columns")
    if len(matching_cols) <= 10:
        for col in matching_cols:
            print(f"  - {col}")
    else:
        print(f"  - {matching_cols[0]}, {matching_cols[1]}, ... (+ {len(matching_cols)-2} more)")
    print()

print("=" * 80)
print("KEY INSIGHTS")
print("=" * 80)
print("""
1. STRUCTURE: This dataset uses a "wide" format where each row is a study and
   many columns are binary indicators (presence/absence of a characteristic).

2. BINARY COLUMNS: Most columns (Grade levels, States, Demographics, etc.)
   appear to be binary indicators - if a study has that characteristic,
   there's likely a value in that column.

3. TOPICS: Studies are tagged with multiple topic areas (STEM, Literacy,
   Early Childhood, etc.) allowing cross-topic analysis.

4. GEOGRAPHY: Very granular geographic data with individual state columns
   plus broader regional groupings.

5. STUDY QUALITY: WWC provides ratings and eligibility determinations for
   each study based on their standards.

6. LINKAGE: The dataset uses IDs (ReviewID, StudyID, InterventionID) to
   link to other tables like Findings.csv.
""")
