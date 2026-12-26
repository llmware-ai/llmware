
"""This example demonstrates creating vector embeddings and running semantic queries with DuckDB.

    DuckDB is an embedded database - there is no server to install, only the python package:
        pip3 install duckdb

    By default, vectors are stored in a local file under the llmware data path - to change the location, use:
        DuckDBConfig().set_config("db_path", "/path/to/my_vectors.duckdb")    (or ":memory:" for a transient db)
"""

import os
from llmware.library import Library
from llmware.retrieval import Query
from llmware.setup import Setup
from llmware.configs import LLMWareConfig


def embeddings_duckdb(library_name):

    print(f"\nstep 1 - creating and populating library: {library_name}...")
    library = Library().create_new_library(library_name)
    sample_files_path = Setup().load_sample_files()
    library.add_files(input_folder_path=os.path.join(sample_files_path, "Agreements"))

    embedding_model = "mini-lm-sbert"

    print(f"\n > Generating embedding vectors and storing in duckdb ...")

    #   note: the only code change to use a different vector_db is changing the name in this method
    library.install_new_embedding(embedding_model_name=embedding_model, vector_db="duckdb")

    q = Query(library)
    print(f"\n > Running a query for 'Salary'...")
    query_results = q.semantic_query(query="Salary", result_count=10, results_only=True)

    for i, entries in enumerate(query_results):

        text = entries["text"]
        document_source = entries["file_source"]
        page_num = entries["page_num"]
        vector_distance = entries["distance"]

        if len(text) > 125:
            text = text[0:125] + " ... "

        print("\nupdate: query results - {} - document - {} - page num - {} - distance - {} "
              .format(i, document_source, page_num, vector_distance))

        print("update: text sample - ", text)

    return query_results


if __name__ == "__main__":

    LLMWareConfig().set_active_db("sqlite")

    embeddings_duckdb("embedding_test_duckdb")
