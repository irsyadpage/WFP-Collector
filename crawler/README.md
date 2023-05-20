# WFP-Collector: Crawler


## Directory Structure
* [configurations.py](configurations.py) – Common configurations declaration.
* [constants.py](constants.py) – Common constants definition.
* [crawler.py](crawler.py) – Manage crawling activity execution.
* [functions.py](functions.py) – Common functions declaration.
* [README.md](README.md) – This crawler documentation.
* [run.py](run.py) – Start dataset collection.
* [uploaderNotifier.py](uploaderNotifier.py) – Functions for cloud upload and Telegram notification.
* [validation.py](validation.py) – Functions for validation and filtering of collected data.


## Dataset Collection
WFP-Collector simplified various tasks in the data collection and cleaning process. After a [visit database is created](../database/), **dataset collection** can be started using the following command:

```
python3 crawler/run.py
```

WFP-Collector will start crawling activity by visiting each webpage listed on the created visit database. The following are the parameters of [run.py](run.py):


```
usage: run.py [-h] [-l LABEL] [-d] [-rf] [-sd STARTDELAY] [-mr MAXREPEAT] [-vd VISITDATABASE] [-op OUTPUTPATH] [-up UPLOADPATH] [-t]

Execute crawling activity.

options:
  -h, --help            Show this help message and exit
  -l LABEL, --label LABEL
                        Crawling activity label
  -d, --display         Execute crawling activity in the physical display
  -rf, --repeatFailed   Repeat failed visit
  -sd STARTDELAY, --startDelay STARTDELAY
                        Time to wait (in second) before start the crawling activity
  -mr MAXREPEAT, --maxRepeat MAXREPEAT
                        The maximum number of repetitions for the FAILED visit to be revisited
  -vd VISITDATABASE, --visitDatabase VISITDATABASE
                        File path to the visit database for crawling activity (JSON file)
  -op OUTPUTPATH, --outputPath OUTPUTPATH
                        Directory path to store collected browsing data
  -up UPLOADPATH, --uploadPath UPLOADPATH
                        Directory path to upload the collected data
  -t, --test            Execute crawling activity in a testing environment
```


## Collected Data
By default, the WFP-Collector stores all collected data files from the crawling activity inside the [output](../output/) folder. Suppose the user wants to save storage space. In that case, they can set the WFP-Collector to **compress** the collected files by adding the following options to the `config` object in [config.json](../config.json) file:

```
"pcap.data": "COMPRESS",
"data.html": "COMPRESS",
"data.har": "COMPRESS",
"data.screenshotVisible": "COMPRESS",
"data.activity": "COMPRESS",
"data.visitLog": "COMPRESS_REMOVE_SUCCEED",
"data.stemLog": "COMPRESS_REMOVE_SUCCEED",
"data.tbdLog": "COMPRESS_REMOVE_SUCCEED"

```

The `"COMPRESS"` option instructs the WFP-Collector to compress the collected file after completing a webpage visit. The `"COMPRESS_REMOVE_SUCCEED"` option has a similar effect but removes the file if the webpage visit is completed successfully without failure. By default, WFP-Collector removes the log files after a webpage visit has a `SUCCEED` status.  There are other possible file handling options as defined under the `file` class in [constants.py](constants.py).

By default, WFP-Collector will save the visible webpage screenshot. If the user intends to also capture a full webpage screenshot (including non-visible parts) add the following options to the `config` object in [config.json](../config.json) file: 

```
"data.screenshotFull": "SAVE"
```
If the user intends to compress the full webpage screenshot, change the `SAVE` value to `COMPRESS`.


## Filtering and Validation
The data filtering and validation procedures in [validation.py](validation.py) are mostly related to the WFP experiment. Any additional procedures can be quickly added to the [validation.py](validation.py) file if needed. By default, WFP-Collector ensures that the visited webpage does not contain error webpage response, Tor-denied content, and CAPTCHA content. In addition, WFP-Collector validates the visited webpage's URL by ensuring it is identical to the requested URL based on the following criteria:
- `protocol` - The URL's protocol (e.g. `https` or `http`)
- `subdomain` - The URL's subdomain (e.g. `www.blog` in `www.blog.example.com`)
- `domain` - The URL's domain (e.g. `example` in `www.blog.example.com`)
- `suffix` - The URL's suffix (e.g. `com`, `net` or `co.uk`)
- `path` - The URL's path (e.g. `/category/article.html` in `https://www.blog.example.com/category/article.html`)

By default, WFP-Collector only uses `protocol` and `domain` criteria to check the identicalness between the request and webpage URLs. To enable a check on all criteria check, add the following options to the `config` object in the [config.json](../config.json) file:

```
"validate.webpageURL": {
  "protocol": true,
  "subdomain": true,
  "domain": true, 
  "suffix": true,
  "path": true
}
```

WFP-Collector allows users to set **minimum file size requirements** and **captured packet count**. If any data files from a webpage visit fail to meet these minimum requirements, the webpage visit will be labelled as `FAILED`. These requirements can be changed as needed. As an example, the user can set requirements of `1024 Bytes` for minimum data file size and `50 packets` for minimum captured packet count by adding the following options to the `config` object in the [config.json](../config.json) file:

```
"validate.minSizeHTML": 1024,
"validate.minSizePNG": 1024,
"validate.minSizeHAR": 1024,
"validate.minSizePcap": 1024,
"validate.minSizeVisitLog": 1024,
"validate.minSizeStemLog": 1024,
"validate.minSizeTBDLog": 1024,
"validate.minCapturedPackets": 50
```

NOTE: All the above value is in byte unit, except for `"minCapturedPackets"` which accept integer value.


## Tips and Tricks
* All configurations in [configurations.py](configurations.py) can be overridden by adding an option to the `config` object in [config.json](../config.json) file. Certain possible value for the option is defined in [constants.py](constants.py).
* The `status` for each visit instance has 3 possible value: `PENDING`, `SUCCEED` and `FAILED`, as defined in [constants.py](constants.py).
* By default, the WFP-Collector will upload the collected data to the cloud after ten consecutive webpage visits. Modify the `cloud.uploadBatch` option if the user intends to trigger cloud upload on different numbers of completed visits.

