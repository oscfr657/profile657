# Profile657 #

A simple "vibe coded" Django signup and login app.

## Requirements ##

* Django

## Tested with ##

```
Python==3.14
django==6.0.8
```

## Installation ###

### Install with pip ###

``` bash
pip install -U git+https://github.com/oscfr657/profile657.git@main
```

### Django settings ###

In the settings file

add to the INSTALLED_APPS

``` python
INSTALLED_APPS = [
    'django.contrib.auth',
    'profile657',
]
```

and 

``` python
PROFILE657_SIGNUP_LOCKED = True
PROFILE657_PASSWORD_DELEGATION = False
PROFILE657_MAGIC_LINK = False

LOGIN_URL = '/login/'
LOGIN_REDIRECT_URL = '/profile/'
```

### Django url ###

To the django projects' url.py add

``` python
from django.urls import path, include
```

and

``` python
urlpatterns += [
    path('', include('profile657.urls')),
    path('', include('django.contrib.auth.urls')),
]
```

### Database configuration ###

``` bash
python manage.py makemigrations
python manage.py migrate
```

### Collectstatic ###

``` bash
python manage.py collectstatic
```

### Email settings ###

set email settings

``` python
EMAIL_BACKEND = "django.core.mail.backends.smtp.EmailBackend"
EMAIL_HOST = "smtp.example.com"
EMAIL_PORT = 465
EMAIL_HOST_USER = "host@example.com"
EMAIL_HOST_PASSWORD = "password"
DEFAULT_FROM_EMAIL = 'host@example.com'
SERVER_EMAIL = 'server@example.com'
ADMINS = (
  ('Login Admin', 'login@example.com'),
)
EMAIL_USE_TLS = True
#EMAIL_USE_SSL = True
```

## For development ##

### Create a new release ###

#### Make migrations ####

``` bash
python manage.py makemigrations
python manage.py migrate
```

#### Run black ####

``` bash
python3 -m venv env
source env/bin/activate
python -m pip install black
python -m black . -S -t py312 -t py313 -t py314 --extend-exclude .migrations --diff
python -m black . -S -t py312 -t py313 -t py314 --extend-exclude .migrations
```

#### Run tests ####

``` bash 
python manage.py test profile657
```

#### Run Playwright tests ####

The browser tests are written in TypeScript and are located in tests/playwright.

They require

* Node.js and npm
* Google Chrome
* the site running on http://localhost:8000
* an open signup, `PROFILE657_SIGNUP_LOCKED = False` or an active Key without a password and with invites left
* `LOGIN_URL` and `LOGIN_REDIRECT_URL` set as in [Django settings](#django-settings)

Install the dependencies

``` bash
cd tests/playwright
npm ci
```

Run all tests

``` bash
npm test
```

**Note:** every full run creates a real user, with a username that starts with `pw_e2e_`,
and uses one invite if the active Key has a limit. Use a development database.

Run all tests except the one that creates a user

``` bash
npm run test:no-user
```

Run the tests in one file

``` bash
npm test -- specs/signup.spec.ts
```

Run the tests against another address

``` bash
PLAYWRIGHT_BASE_URL=http://localhost:8080 npm test
```

Show the report from the last run

``` bash
npx playwright show-report
```

Check the types

``` bash
npm run typecheck
```

Update version in VERSION.txt

#### Build release ####

``` bash
python -m pip install build
python -m build --sdist
```

Update CHANGELOG.md

#### Publish to Git ####

``` bash
git commit -a -m 'Changelog message.'
git push
```

## TODO: ##

feat: make settings site aware
feat: internationalization
