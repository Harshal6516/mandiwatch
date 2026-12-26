-- Sources space names differently: "Kanpur(Grain)" and "Kanpur (Grain)" are the same.
CREATE OR REPLACE MACRO tidy_name(name) AS
    trim(regexp_replace(regexp_replace(name, '\s*\(\s*', ' (', 'g'), '\s+', ' ', 'g'));

-- Markets were renamed in 2025 and 2026: "Pune", "Pune APMC" and "APMC Pune " are one market.
CREATE OR REPLACE MACRO mandi_name(name) AS
    array_to_string(
        list_filter(string_split(tidy_name(name), ' '), lambda word: word <> 'APMC'), ' '
    );
