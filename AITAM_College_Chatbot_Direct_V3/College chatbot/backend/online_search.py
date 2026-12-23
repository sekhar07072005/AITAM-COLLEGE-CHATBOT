
import requests

API_URL = "https://en.wikipedia.org/w/api.php"

HEADERS = {
    "User-Agent": "CampusMind/1.0"
}


def search_online(question):

    # Search Wikipedia
    params = {
        "action": "query",
        "list": "search",
        "srsearch": question,
        "srlimit": 3,
        "format": "json"
    }

    response = requests.get(
        API_URL,
        params=params,
        headers=HEADERS,
        timeout=20
    )

    response.raise_for_status()

    results = response.json()["query"]["search"]

    if not results:
        return "No online information found."

    page_ids = "|".join(
        str(item["pageid"]) for item in results
    )

    # Retrieve article introductions
    params = {
        "action": "query",
        "pageids": page_ids,
        "prop": "extracts",
        "exintro": 1,
        "explaintext": 1,
        "exchars": 1200,
        "format": "json"
    }

    response = requests.get(
        API_URL,
        params=params,
        headers=HEADERS,
        timeout=20
    )

    response.raise_for_status()

    pages = response.json()["query"]["pages"]

    information = []

    for item in results:

        page = pages.get(str(item["pageid"]), {})

        information.append(
            f"Title: {item['title']}\n"
            f"Information: {page.get('extract', 'No description available')}\n"
            f"Source: https://en.wikipedia.org/?curid={item['pageid']}"
        )

    return "\n\n".join(information)


if __name__ == "__main__":

    question = input("Enter your search question: ")

    try:
        answer = search_online(question)
        print("\nOnline Search Results:\n")
        print(answer)

    except Exception as error:
        print("Search error:", error)
