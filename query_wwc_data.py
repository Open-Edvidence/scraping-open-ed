#!/usr/bin/env python3
"""
WWC Data Query Examples

This script demonstrates how to query and analyze the WWC Studies dataset
for common research questions.
"""

import pandas as pd

# Load the data
print("Loading WWC Studies dataset...")
df = pd.read_csv('wwc individual study table/Studies.csv', low_memory=False)
print(f"Loaded {len(df):,} studies\n")

# ============================================================================
# EXAMPLE QUERIES
# ============================================================================

print("=" * 80)
print("EXAMPLE 1: High-quality literacy studies for elementary grades")
print("=" * 80)

query1 = df[
    (df['Study_Rating'] == 'Meets WWC standards without reservations') &
    (df['Topic_Literacy'].notna()) &
    ((df['Grade_1'].notna()) | (df['Grade_2'].notna()) |
     (df['Grade_3'].notna()) | (df['Grade_4'].notna()) | (df['Grade_5'].notna()))
]

print(f"Found {len(query1)} studies\n")
print("Sample studies:")
for idx, row in query1.head(5).iterrows():
    print(f"  • {row['Intervention_Name']}")
    print(f"    {row['Citation'][:100]}...")
    print(f"    Design: {row['Study_Design']}")
    print()

# ============================================================================
print("=" * 80)
print("EXAMPLE 2: RCTs in mathematics conducted in California")
print("=" * 80)

query2 = df[
    (df['Study_Design'] == 'Randomized Controlled Trial') &
    (df['Topic_STEM'].notna()) &
    (df['Region_State_California'].notna())
]

print(f"Found {len(query2)} studies\n")
print("Sample studies:")
for idx, row in query2.head(3).iterrows():
    print(f"  • {row['Intervention_Name']}")
    print(f"    Protocol: {row['Protocol']}")
    print(f"    Rating: {row['Study_Rating']}")
    print()

# ============================================================================
print("=" * 80)
print("EXAMPLE 3: Studies focused on English Language Learners")
print("=" * 80)

query3 = df[
    (df['Topic_ELL'].notna()) &
    (df['Study_Rating'].isin(['Meets WWC standards without reservations',
                              'Meets WWC standards with reservations']))
]

print(f"Found {len(query3)} high-quality ELL studies\n")
print("Breakdown by protocol:")
protocol_counts = query3['Protocol'].value_counts().head(5)
for protocol, count in protocol_counts.items():
    print(f"  {protocol}: {count} studies")
print()

# ============================================================================
print("=" * 80)
print("EXAMPLE 4: Early childhood interventions for students with disabilities")
print("=" * 80)

query4 = df[
    (df['Topic_Early_Childhood'].notna()) &
    (df['Topic_SWD'].notna())
]

print(f"Found {len(query4)} studies\n")
print("Study design breakdown:")
design_counts = query4['Study_Design'].value_counts()
for design, count in design_counts.items():
    print(f"  {design}: {count} studies")
print()

# ============================================================================
print("=" * 80)
print("EXAMPLE 5: Most studied interventions (by number of reviews)")
print("=" * 80)

intervention_counts = df['Intervention_Name'].value_counts().head(10)
print("Top 10 most-reviewed interventions:\n")
for i, (intervention, count) in enumerate(intervention_counts.items(), 1):
    print(f"  {i:2}. {intervention}: {count} studies")
print()

# ============================================================================
print("=" * 80)
print("EXAMPLE 6: Create a focused dataset for specific research")
print("=" * 80)

# Create a subset for high-quality reading interventions in grades K-2
reading_k2 = df[
    (df['Study_Rating'].isin(['Meets WWC standards without reservations',
                              'Meets WWC standards with reservations'])) &
    (df['Topic_Literacy'].notna()) &
    ((df['Grade_K'].notna()) | (df['Grade_1'].notna()) | (df['Grade_2'].notna()))
].copy()

# Select only the most important columns
important_cols = [
    'StudyID', 'Citation', 'Intervention_Name', 'Study_Design',
    'Study_Rating', 'Publication_Date', 'Study_Page_URL',
    'Grade_K', 'Grade_1', 'Grade_2',
    'Demographics_of_Study_Sample_English_language_learners',
    'Demographics_of_Study_Sample_Free_or_reduced_price_lunch',
    'Urbanicity_Rural', 'Urbanicity_Suburban', 'Urbanicity_Urban'
]

reading_k2_focused = reading_k2[important_cols]

# Save to CSV
output_file = 'high_quality_early_reading_studies.csv'
reading_k2_focused.to_csv(output_file, index=False)
print(f"Created focused dataset: {output_file}")
print(f"Contains {len(reading_k2_focused)} high-quality early reading studies")
print()

# ============================================================================
print("=" * 80)
print("EXAMPLE 7: Study quality by subject area")
print("=" * 80)

print("Percentage of high-quality studies by topic:\n")

topics = {
    'Literacy': 'Topic_Literacy',
    'STEM': 'Topic_STEM',
    'Early Childhood': 'Topic_Early_Childhood',
    'Social-Emotional Learning': 'Topic_Social_Emotional_Learning_And_Behavior',
    'ELL': 'Topic_ELL'
}

for topic_name, topic_col in topics.items():
    topic_studies = df[df[topic_col].notna()]
    high_quality = topic_studies[
        topic_studies['Study_Rating'].isin([
            'Meets WWC standards without reservations',
            'Meets WWC standards with reservations'
        ])
    ]

    if len(topic_studies) > 0:
        pct = (len(high_quality) / len(topic_studies)) * 100
        print(f"  {topic_name:30} {pct:5.1f}% ({len(high_quality):4}/{len(topic_studies):5} studies)")

print()

# ============================================================================
print("=" * 80)
print("EXAMPLE 8: Geographic coverage analysis")
print("=" * 80)

# Count studies per state
state_cols = [col for col in df.columns if col.startswith('Region_State_')
              and col not in ['Region_State_Midwest', 'Region_State_Northeast',
                            'Region_State_South', 'Region_State_West']]

state_data = []
for col in state_cols:
    state_name = col.replace('Region_State_', '').replace('_', ' ')
    count = df[col].notna().sum()
    if count > 0:
        state_data.append({'State': state_name, 'Studies': count})

state_df = pd.DataFrame(state_data).sort_values('Studies', ascending=False)

print(f"Studies conducted in {len(state_df)} states/territories\n")
print("States with 50+ studies:")
for idx, row in state_df[state_df['Studies'] >= 50].iterrows():
    print(f"  {row['State']:20} {row['Studies']:3} studies")

print()

# ============================================================================
print("=" * 80)
print("EXAMPLE 9: Timeline of study publications")
print("=" * 80)

# Clean publication dates
df_clean = df[df['Publication_Date'].notna()].copy()
df_clean['Year'] = pd.to_numeric(df_clean['Publication_Date'], errors='coerce')
df_clean = df_clean[df_clean['Year'].notna()]

recent_years = df_clean[df_clean['Year'] >= 2020].groupby('Year').size().sort_index()

print("Studies published since 2020:\n")
for year, count in recent_years.items():
    print(f"  {int(year)}: {count:4} studies")

print()

# ============================================================================
print("=" * 80)
print("TIPS FOR WORKING WITH THIS DATA")
print("=" * 80)
print("""
1. Binary columns (Grade levels, States, Topics):
   - Check for .notna() to see if characteristic is present
   - Example: df[df['Grade_3'].notna()] finds all Grade 3 studies

2. Filter by study quality:
   - Use Study_Rating column
   - Focus on "Meets WWC standards" for highest quality evidence

3. Combine multiple criteria with & (and) or | (or):
   - Use parentheses: (condition1) & (condition2)
   - Example: (df['Topic_STEM'].notna()) & (df['Grade_5'].notna())

4. Multiple grade levels:
   - Use: (df['Grade_3'].notna()) | (df['Grade_4'].notna()) | ...
   - This finds studies that include ANY of those grades

5. Save subsets for focused analysis:
   - filtered_df.to_csv('my_subset.csv', index=False)

6. Check the data dictionary:
   - Read ReviewsDictionary.csv to understand field definitions
   - Use it as a reference when writing queries

7. Link to WWC website:
   - Use Study_Page_URL: f"https://ies.ed.gov/ncee/wwc{url}"
""")

print("=" * 80)
print("Analysis complete! Check 'high_quality_early_reading_studies.csv' for example output.")
print("=" * 80)
