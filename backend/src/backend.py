from fastapi import FastAPI

app = FastAPI()

@app.get("/api/events")
def get_events():
    return [
        {
            "id": 1,
            "title": "Pierwszy meetup studencki",
            "Description": "Spotkanie dla członków kół naukowych",
            "city": "Poznań"
        },
        {
            "id": 2,
            "title": "Drugi meetup studencki",
            "Description": "Spotkanie dla członków samorządu studenckiego",
            "city": "Poznań"
        },
        {
            "id": 3,
            "title": "Trzeci meetup studencki",
            "Description": "Spotkanie dla członków organizacji studenckich",
            "city": "Poznań"
        },
    ]