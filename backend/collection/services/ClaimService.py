#Will provide a method to extract claims from a given transcript and isnert
#them into the database if they are not already present
import sqlite3

def extract_claims_from_transcripts_with_no_claims():
    print("Extracting claims from transcripts with no claims...")