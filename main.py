from fastapi import FastAPI, Form
from fastapi.responses import HTMLResponse
from jinja2 import Environment, FileSystemLoader
import threading

from app.db import (
    get_conn,
    init_db,
    get_main_categories,
    get_subcategories_by_parent,
    get_category_by_id,
    get_activities_by_subcategory,
    search_everything,
)
from app.watcher import process_existing_files, watch_raw_folder

app = FastAPI(title="Tourist LLM Pipeline")

env = Environment(loader=FileSystemLoader("templates"))
template = env.get_template("category_template.html")


@app.on_event("startup")
def startup_event():
    conn = get_conn()
    #try:
       # init_db(conn)
    #finally:
       # conn.close()

    print("✅ Database initialized")

    process_existing_files()
    print("✅ Existing raw files processed")

    thread = threading.Thread(target=watch_raw_folder, daemon=True)
    thread.start()


@app.get("/", response_class=HTMLResponse)
async def root():
    conn = get_conn()
    try:
        main_categories = get_main_categories(conn)
        return template.render(
            view="categories",
            main_categories=main_categories,
        )
    finally:
        conn.close()


@app.get("/category/{category_id}", response_class=HTMLResponse)
async def view_category(category_id: int):
    conn = get_conn()
    try:
        category = get_category_by_id(conn, category_id)
        if not category or category["parent_id"] is not None:
            return HTMLResponse("<h2>Main category not found.</h2>", status_code=404)

        subcategories = get_subcategories_by_parent(conn, category_id)

        return template.render(
            view="subcategories",
            main_category=category,
            subcategories=subcategories,
        )
    finally:
        conn.close()


@app.get("/subcategory/{subcategory_id}", response_class=HTMLResponse)
async def view_subcategory(subcategory_id: int):
    conn = get_conn()
    try:
        subcategory = get_category_by_id(conn, subcategory_id)
        if not subcategory or subcategory["parent_id"] is None:
            return HTMLResponse("<h2>Subcategory not found.</h2>", status_code=404)

        parent = get_category_by_id(conn, subcategory["parent_id"])
        activities = get_activities_by_subcategory(conn, subcategory_id)

        return template.render(
            view="activities",
            main_category=parent,
            subcategory=subcategory,
            data=activities,
        )
    finally:
        conn.close()


@app.post("/search", response_class=HTMLResponse)
async def search(query: str = Form(...)):
    conn = get_conn()
    try:
        query = query.strip().lower()
        results = search_everything(conn, query)

        return template.render(
            view="search",
            query=query,
            data=results,
        )
    finally:
        conn.close()