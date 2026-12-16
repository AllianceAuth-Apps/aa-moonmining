<div align="center">

<h1>Moon Mining</h1>

[![release](https://img.shields.io/pypi/v/aa-moonmining?label=release)](https://pypi.org/project/aa-moonmining/)
[![python](https://img.shields.io/pypi/pyversions/aa-moonmining)](https://pypi.org/project/aa-moonmining/)
[![alliance auth](https://img.shields.io/badge/alliance_auth-4.x_%7C_5.x-blue)](https://gitlab.com/allianceauth/allianceauth)
[![CI/CD](https://github.com/AllianceAuth-Apps/aa-moonmining/actions/workflows/ci-cd.yaml/badge.svg)](https://github.com/AllianceAuth-Apps/aa-moonmining/actions/workflows/ci-cd.yaml)
[![codecov](https://codecov.io/github/AllianceAuth-Apps/aa-moonmining/graph/badge.svg?token=D7eoz4PH8U)](https://codecov.io/github/AllianceAuth-Apps/aa-moonmining)

Track your moon extractions and scout new moons.

**[Installation](#installation)** · **[User Guide](#user-guide)** · **[Discord](https://discord.gg/zmh52wnfvM)**

<img src="https://raw.githubusercontent.com/AllianceAuth-Apps/aa-moonmining/main/assets/extractions.png" width="700" alt="Moon Mining list of upcoming extractions">
<br><br>

</div>

## Features

- **Extractions**: See what is coming up and what is past for all refineries of your corporations, with chunk arrival times, status and ores
- **Moon scouting**: Find the best moons in your area by combining the survey scans of all your pilots into one shared database
- **Mining ledger**: See who mined what from each extraction – both your corporation members and any randoms who showed up
- **Reports**: See how much your moons could earn you per month, and how much each member has mined, alts included
- **ESI pricing**: Moons and extractions are valued with the average market prices from ESI – either directly by ore or by their reprocessed materials
- **Permissions**: Control separately who can see extractions, all moons, mining ledgers and reports, and who can upload surveys or add corporations
- **Import & export**: Transfer your moon data as CSV files, e.g. to synchronize it between Alliance Auth instances

> [!NOTE]
> Moon Mining is an app for [Alliance Auth](https://gitlab.com/allianceauth/allianceauth), the popular community platform for managing EVE Online groups. You need a running Alliance Auth installation to use it.

Extraction details | Mining ledger
:--: | :--:
[![Extraction details](https://raw.githubusercontent.com/AllianceAuth-Apps/aa-moonmining/main/assets/extraction_details.png)](https://raw.githubusercontent.com/AllianceAuth-Apps/aa-moonmining/main/assets/extraction_details.png) | [![Mining ledger](https://raw.githubusercontent.com/AllianceAuth-Apps/aa-moonmining/main/assets/mining_ledger.png)](https://raw.githubusercontent.com/AllianceAuth-Apps/aa-moonmining/main/assets/mining_ledger.png)
**All moons** | **Moon details**
[![All moons](https://raw.githubusercontent.com/AllianceAuth-Apps/aa-moonmining/main/assets/moons.png)](https://raw.githubusercontent.com/AllianceAuth-Apps/aa-moonmining/main/assets/moons.png) | [![Moon details](https://raw.githubusercontent.com/AllianceAuth-Apps/aa-moonmining/main/assets/moon_details.png)](https://raw.githubusercontent.com/AllianceAuth-Apps/aa-moonmining/main/assets/moon_details.png)
**Upload surveys** | **Income report**
[![Upload surveys](https://raw.githubusercontent.com/AllianceAuth-Apps/aa-moonmining/main/assets/upload_surveys.png)](https://raw.githubusercontent.com/AllianceAuth-Apps/aa-moonmining/main/assets/upload_surveys.png) | [![Income report](https://raw.githubusercontent.com/AllianceAuth-Apps/aa-moonmining/main/assets/report.png)](https://raw.githubusercontent.com/AllianceAuth-Apps/aa-moonmining/main/assets/report.png)

*All ore compositions and ISK values shown are fake.*

### Limitations

- **Past extractions**: Extractions that were completed or canceled before you added a corporation are not shown, because ESI only returns active ones
- **Missing ores and values**: Some extractions may have no ores or value, because the app gets this information from notifications and ESI only returns the latest ones
- **Jackpots**: The app can't tell you whether an extraction is a jackpot, because the notifications don't include the ore quality
- **Discord notifications**: The app doesn't forward moon mining notifications to Discord – use [Structures](https://github.com/AllianceAuth-Apps/aa-structures) for that

### Related apps

These apps work well together with Moon Mining:

- [Discord Notify](https://github.com/AllianceAuth-Apps/aa-discordnotify): Forward admin notifications to Discord as DMs, e.g. when someone adds a corporation
- [Opcalendar](https://gitlab.com/paulipa/allianceauth-opcalendar): Show your extractions in a calendar together with your fleet operations
- [Structures](https://github.com/AllianceAuth-Apps/aa-structures): Forward moon mining notifications to Discord channels, e.g. when an extraction has finished

## Installation

### Step 1 - Check prerequisites

Moon Mining needs the app [django-eveuniverse](https://github.com/AllianceAuth-Apps/django-eveuniverse) to function. Please make sure it is installed before continuing.

### Step 2 - Install app

Make sure you are in the virtual environment (venv) of your Alliance Auth installation. Then install the newest release from PyPI:

```bash
pip install aa-moonmining
```

### Step 3 - Configure settings

Add `'moonmining'` to `INSTALLED_APPS`.

Add the following lines to your `local.py` to enable the regular updates:

```python
CELERYBEAT_SCHEDULE["moonmining_run_regular_updates"] = {
    "task": "moonmining.tasks.run_regular_updates",
    "schedule": 600,  # 10 minutes
}
CELERYBEAT_SCHEDULE["moonmining_run_report_updates"] = {
    "task": "moonmining.tasks.run_report_updates",
    "schedule": 3600,  # 1 hour
}
CELERYBEAT_SCHEDULE["moonmining_run_value_updates"] = {
    "task": "moonmining.tasks.run_calculated_properties_update",
    "schedule": 86400,  # 1 day
}
```

You can add additional settings if you want to change any defaults. See [Settings](#settings) for the full list.

### Step 4 - Finalize installation

Run migrations & copy static files:

```bash
python manage.py migrate
python manage.py collectstatic --noinput
```

Restart your supervisor services for Auth.

### Step 5 - Load ores from ESI

Run the following command to load all ores from ESI. This has to be done only once.

```bash
python manage.py moonmining_load_eve
```

Please wait until the loading is complete before continuing.

> [!TIP]
> You can monitor the progress on the Auth dashboard. As long as the task queue shows more than 0 tasks, the process is most likely still ongoing.

### Step 6 - Load prices from ESI

Run the following command to load the current prices from ESI:

```bash
python manage.py moonmining_calculate_all
```

Please wait until the loading is complete before continuing.

### Step 7 - Update EVE Online API application

Add the following scopes to the EVE Online application used by your Auth installation:

- `esi-characters.read_notifications.v1`
- `esi-corporations.read_structures.v1`
- `esi-industry.read_corporation_mining.v1`
- `esi-universe.read_structures.v1`

### Step 8 - Set up permissions

Finally, define which users and groups have access to which parts of the app. See [Permissions](#permissions) for details.

Congratulations! You are now ready to use Moon Mining!

## Updating

```bash
pip install -U aa-moonmining

python manage.py migrate

python manage.py collectstatic --noinput
```

Finally restart your AA supervisor services.

## User Guide

This section explains how to use the app.

### Adding corporations

To see the extractions and mining ledgers of a corporation, click on "Add Corporation" on the Extractions page and select a character of that corporation. The app then updates the data of that corporation regularly from ESI. You can add as many corporations as you like.

### Uploading moon surveys

To add moons to your database, click on "Upload Surveys" in the top bar. Then paste the results of your survey scans into the form, e.g. from the EVE client or Discord. The rarity class and value of each moon are calculated automatically.

### Labels

You can label your moons to help with organizing them. For example, if you rented out some of your moons, add the label "Rented out to X" to them. The label is then shown for those moons and their extractions.

Labels are created on the admin site under "Labels" and can then be assigned to a moon under "Moons".

### Pricing

All prices are based on the average market prices from ESI. These are the same prices you see in the EVE client, e.g. in the mining ledger or for fitting costs. They can be slightly different from Jita prices, since they are an average across all of New Eden.

Ore prices can be calculated in two different ways:

- **Default pricing**: Uses the average market prices of the ores directly. The main benefit is that you see the same prices in the app and in the EVE client, e.g. when scheduling an extraction.
- **Reprocess pricing**: Calculates the price of an ore as the sum of its reprocessed materials. Ores are rarely sold directly on the market, since the materials are much smaller in volume and often worth more. This makes the values more accurate, but they can differ a lot from what you see in the EVE client.

You can choose the method with the settings `MOONMINING_USE_REPROCESS_PRICING` and `MOONMINING_REPROCESSING_YIELD`. After changing them, restart your AA services and recalculate all prices:

```bash
python manage.py moonmining_calculate_all
```

> [!TIP]
> You can see the current prices of all ores in the ore prices report.

## Permissions

This is an overview of all permissions used by this app. Note that all permissions are in the "general" section.

Name | Purpose | Code
-- | -- | --
Can access the moonmining app | User can access the app. All other permissions require this one. | `moonmining.basic_access`
Can access extractions and view owned moons | User can see all extractions and the moons owned by your corporations. | `moonmining.extractions_access`
Can access reports | User can see the reports. | `moonmining.reports_access`
Can view all known moons | User can see all moons in the database. | `moonmining.view_all_moons`
Can upload moon scans | User can upload moon surveys and see the moons they uploaded. | `moonmining.upload_moon_scan`
Can add refinery owner | User can add corporations. Also needs `moonmining.extractions_access` to see the button. | `moonmining.add_refinery_owner`
Can view moon ledgers | User can see the mining ledgers of past extractions. Also requires access to extractions. | `moonmining.view_moon_ledgers`

## Settings

Here is a list of available settings for this app. They can be configured by adding them to your AA settings file (`local.py`).

Note that all settings are optional and the app will use the documented default settings if they are not used.

Name | Description | Default
-- | -- | --
`MOONMINING_ADMIN_NOTIFICATIONS_ENABLED` | Whether admins are notified about important events, e.g. when someone adds a corporation. | `True`
`MOONMINING_COMPLETED_EXTRACTIONS_HOURS_UNTIL_STALE` | Number of hours an extraction is still shown on the upcoming extractions tab after its ready time has passed. | `12`
`MOONMINING_DAYS_PER_MONTH` | Average number of days per month used for calculating moon values. | `30.4`
`MOONMINING_OVERWRITE_SURVEYS_WITH_ESTIMATES` | Whether uploaded surveys are automatically overwritten by product estimates from extractions to keep the moon values current. | `False`
`MOONMINING_REPROCESSING_YIELD` | Reprocessing yield used for calculating reprocess prices. | `0.85`
`MOONMINING_USE_REPROCESS_PRICING` | Whether to calculate ore prices from their reprocessed materials. Uses the ore prices directly when switched off. | `False`
`MOONMINING_VOLUME_PER_DAY` | Maximum ore volume per day used for calculating moon values. | `960400`

## Management Commands

The following management commands are available to perform administrative tasks:

Name | Description
-- | --
`moonmining_calculate_all` | Update all prices and recalculate the values of all moons and extractions.
`moonmining_export_moons` | Export the ore makeup of all moons to a CSV file, which can be imported with `moonmining_import_moons`.
`moonmining_import_moons` | Import moons from a CSV file.
`moonmining_load_eve` | Load all ores from ESI.
`moonstuff_export_moons` | Export all moons from aa-moonstuff v1 to a CSV file, which can be imported with `moonmining_import_moons`.

> [!TIP]
> Run any command with `-h` to see all options.

### CSV format

Example of the CSV format used by `moonmining_export_moons`, `moonmining_import_moons` and `moonstuff_export_moons`:

```plain
moon_id,ore_type_id,amount
40002768,45512,0.191399
40002768,46685,0.0928981
40002768,46678,0.463296
40002768,46679,0.252407
40002788,46681,0.170678
40002788,46687,0.335634
40002788,46683,0.40017
40002788,45511,0.0935172
```

## Support & Contribution

For bugs and feature requests, please open an [issue](https://github.com/AllianceAuth-Apps/aa-moonmining/issues). For questions, join our [Discord](https://discord.gg/zmh52wnfvM) server.

Contributions are welcome! Please discuss your idea on Discord first.

## Credits

This project started in 2019 as a fork of [aa-moonstuff](https://gitlab.com/colcrunch/aa-moonstuff), but has diverged heavily since then. Thanks to @colcrunch for providing a great starting point.

"EVE", "EVE Online", "CCP", and all related logos and images are trademarks or registered trademarks of CCP hf.
