# This file is used to store column names for each file, for quick reference throughout development

# Table 1: Patents: g_patent.tsv
['patent_id', 'patent_type', 'patent_date', 'patent_title', 'wipo_kind', 'num_claims', 'withdrawn', 'filename']

# Table 2: Inventors: g_inventor_disambiguated.tsv
['patent_id', 'inventor_sequence', 'inventor_id', 'disambiguated_inventor_name_first', 'disambiguated_inventor_name_last', 'gender_code', 'location_id']

# Table 3: Locations: g_location_disambiguated.tsv
['location_id', 'disambig_city', 'disambig_state', 'disambig_country', 'latitude', 'longitude', 'county', 'state_fips', 'county_fips']

# Table 4: Abstract: g_patent_abstract.tsv
['patent_id', 'patent_abstract']

# Table 5: Assignee: g_assignee_disambiguated.tsv
['patent_id', 'assignee_sequence', 'assignee_id', 'disambig_assignee_individual_name_first', 'disambig_assignee_individual_name_last', 'disambig_assignee_organization', 'assignee_type', 'location_id']

Assignee types:


# Table 6: Application: g_application.tsv

['application_id', 'patent_id', 'patent_application_type', 'filing_date', 'series_code', 'rule_47_flag']
