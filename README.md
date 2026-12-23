# My Library (Django + REST API)

A small library-management project for learning Django.
It turns a **static HTML page** into **dynamic Django templates** and also exposes a **REST API**.

## Run it

```bash
python -m venv venv
source venv/bin/activate          # Windows: venv\Scripts\activate
pip install -r requirements.txt
python manage.py migrate
python manage.py seed_data        # optional sample data
python manage.py createsuperuser  # for /admin/ and API writes
python manage.py runserver
```

Website: http://127.0.0.1:8000/  |  API: http://127.0.0.1:8000/api/  |  Admin: http://127.0.0.1:8000/admin/

## How a request travels

```
Browser -> config/urls.py -> library/urls.py -> library/views.py -> library/models.py (DB)
                                                     |
                                       library/templates/*.html  -> Browser
```

## Where things live

| File | What it does |
|---|---|
| `static_mockup/books_static.html` | The STATIC "before" page (hardcoded text). Open it in a browser. |
| `library/models.py` | 12 models: Category, Author, Publisher, Book, Member, Borrow, Review, Fine, Reservation, Announcement, LibraryEvent, BookRequest |
| `library/forms.py` | ModelForms for Book, Member, Borrow, Review |
| `library/views.py` | Function-based views (home, book_list, book_detail, borrow_create, return_book) and class-based views (CRUD, lists) |
| `library/urls.py` | Website URLs |
| `library/templates/library/` | Dynamic templates. `base.html` is the shared layout |
| `library/static/library/style.css` | CSS |
| `library/serializers.py`, `api_views.py`, `api_urls.py` | REST API |
| `library/management/commands/seed_data.py` | Sample data |
| `library/tests.py` | Tests. Run `python manage.py test` |

## Concepts covered (and where to see them)

- **Static vs dynamic template**: compare `static_mockup/books_static.html` with `book_list.html`
- **Template tags**: `{% for %}`, `{% if %}`, `{% url %}`, `{% extends %}`, `{% block %}`, `{% include %}`, `{% csrf_token %}`
- **Pagination**: `book_list` view (Paginator) and `paginate_by` in the ListViews
- **ORM**: `filter`, `Q`, `select_related`, `aggregate(Avg)`, reverse relations like `author.books.all`
- **FBV vs CBV**: same project uses both, compare them in `views.py`
- **Forms**: `ModelForm` + `form.is_valid()` + validation (`clean_book`)
- **REST API**: ViewSets + Router, search, ordering, pagination, custom actions

## API cheat sheet

| Method | URL | Notes |
|---|---|---|
| GET | `/api/books/` | list, 5 per page. Try `?search=python`, `?ordering=-price`, `?page=2` |
| GET | `/api/books/1/` | one book |
| GET | `/api/books/1/reviews/` | reviews of a book |
| POST | `/api/books/` | create (login required) |
| PUT/PATCH/DELETE | `/api/books/1/` | update/delete (login required) |
| POST | `/api/borrows/1/return/` | return a book (adds fine if late) |

Same pattern for `/api/authors/`, `/api/categories/`, `/api/publishers/`, `/api/members/`, `/api/borrows/`, `/api/reviews/`, `/api/fines/`.
Log in for write access at `/api-auth/login/`, or use `curl -u user:pass`.

## Learning exercises

1. Add a `language` field to `Book`, run `makemigrations` + `migrate`, show it in the list and detail pages.
2. Add an "Authors" search box like the one on the books page.
3. Convert any free static HTML template (portfolio, restaurant) using the same steps: model, view, URL, template.
4. Add login so only staff can add/edit/delete books (`LoginRequiredMixin`).
5. Add `/api/books/?category=1` filtering.

## Note

The website pages have no login on purpose, to keep the code simple while learning.
Before deploying anywhere public, add authentication, set `DEBUG = False`, and move `SECRET_KEY` to an environment variable.


## Version 2: what is new

**4 new models**

| Model | Purpose | Where it appears |
|---|---|---|
| Reservation | A member reserves a book (useful when it is out of stock) | Book page, `/reservations/`, member page |
| Announcement | Notices for the dashboard | Dashboard (add them in the admin panel) |
| LibraryEvent | Reading clubs, talks, workshops | Dashboard, `/events/` |
| BookRequest | A member asks the library to buy a book | `/book-requests` page at `/requests/` |

Also new: `Book.language`, a member profile page, a fines page (mark fines paid), borrow/reservation status tabs, sort and "in stock only" filters, and a sidebar dashboard layout.

**New API endpoints:** `/api/reservations/`, `/api/announcements/`, `/api/events/`, `/api/book-requests/`
