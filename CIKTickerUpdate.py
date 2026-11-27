
from pymongo import MongoClient
from pymongo.collection import Collection
from dotenv import load_dotenv
from financialUtils import fetch_ticker,fetch_cik
import os
load_dotenv()
uri = os.getenv('MONGODB_URI')



def createCikTickerCollection(
        stock_text_file: str,
        collection: Collection
) -> None:
    """
    Receives a json file with the stock data
    does ETL in MongoDB.
    Args:
        stock_text_file: The json document with all the stocks.
        collection: The collection to use in MongodB.
    """
    import json

    json_obj = json.loads(
        stock_text_file
    )
    
    ciks: list[dict[str]] = []
    for stock in json_obj.values():
        ciks.append(
            stock
        )

    with open('/Users/jjmr86/coding/cik_adjusted.json','w') as w:
        json.dump(ciks, w, ensure_ascii=False, indent=4)   
    #inject the object in the database
    collection.insert_many(ciks)
    print("jsonData inserted successfully")





    
if __name__ == "__main__":
    # client = MongoClient(uri, server_api=ServerApi('1'),tls=True,tlsCaFile=certifi.where())
    client = MongoClient(uri)

    db = client["test"]
    collection=db['tickerCIK']
    file= "/Users/jjmr86/coding/cik.json"
    with open(file, encoding='utf-8') as f:
        file_text = f.read()
    createCikTickerCollection(file_text,collection)

    print(fetch_cik('rost',collection))
    file=['CIK000019617.json','CIK0000002098.json']
    ciks=[int(e[:-5].lstrip("CIK").lstrip("0"))for e in file]
    print(fetch_ticker(ciks,collection))