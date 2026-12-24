-- Every row is either in the headline population or carries exactly one exclusion reason.
select * from {{ ref('int_transfer_quotes') }}
where is_headline = (exclusion_reason is not null)
