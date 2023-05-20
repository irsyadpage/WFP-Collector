############################################################
# Common Configurations Declaration
############################################################

import os
import pathlib
import socket
import constants as const


class main:
    """ Main crawling activity configurations """
    # Crawling activity name
    label: str = 'Batch_A'
    # Database filename (ending with ".json")
    visitDatabaseFilename: str = 'visit_database.json'
    # Set the system hostname
    hostname: str = socket.gethostname()
    # Log filename for crawling activity
    crawlerLogFilename: str = '__crawler__.log'
    # Status filename (JSON file) for management of crawling activity ([FUTURE_FEATURE])
    crawlerStatusFilename: str = '__status__.json'
    # Database filename (JSON file) for management of crawling activity
    crawlerDatabaseFilename: str = '__database__.json'
    # Run crawler execution in testing procedure
    test: bool = False


class path:
    """ File and directory path configurations """
    # [Directory Path] WFP-Collector project
    project: str = str(pathlib.Path(__file__).parent.parent.resolve())
    # [File Path] JSON configuration file
    configuration = os.path.join(project, 'config.json')
    # [File Path] Python package requirements file
    requirements: str = os.path.join(project, 'requirements.txt')
    # [Directory Path] 3rd-party binaries
    app: str = os.path.join(project, 'app')
    # [Directory Path] Tor Browser
    browser: str = os.path.join(app, 'tor-browser')
    # [Binary File Path] Mozilla Geckodriver
    gecko: str = os.path.join(app, 'geckodriver')
    # [JSON File Path] Visit database file (contains list of visit data)
    database: str = ''
    # [Directory Path] Store collected browsing data
    output: str = ''


class wait:
    """ Waiting time configurations """
    # [Value in second] Delay time before invokes manage_crawling_activity()
    beforeStartCrawling: int = 0
    # [Value in second] To ensure browsing window sized correctly
    windowResize: int = 1
    # [Value in second] To ensure webpage load completely.
    afterWebpageLoad: int = 5  # Based on Juarez et al. (2014)
    # [Value in second] Wait for the whole webpage visit activity to completed. Context: STEM connecting timeout = 90 seconds and Selenium webpage loading timeout = 300 seconds
    webpageVisitActivity: int = 90 + 300 + 5 + 1  # [STEM Timeout] + [Selenium Timeout] + [wait.afterWebpageLoad] + [wait.windowResize]
    # [Value in second] Wait between visit instance.
    beforeNextVisit: int = 5  # Based on Juarez et al. (2014)


class crawler:
    """ Crawling environment configurations """
    # Write crawling activity information file
    writeActivityInformation: bool = True
    # Run crawling activity in virtual display (headless browsing)
    useVirtualDisplay: bool = True
    # Tablet and mobile user-agent string, based on Tor Browser for Android 102.2.1-Release (12.0.5)
    responsiveUserAgent: str = 'Mozilla/5.0 (Android 10; Mobile; rv:102.0) Gecko/102.0 Firefox/102.0'
    # [Value in pixel unit] Desktop screen size (Width, Height) in portrait-orientation
    screenSizeDesktop: tuple[int, int] = (1920, 1080)  # Based on: https://gs.statcounter.com/screen-resolution-stats/desktop/worldwide
    # [Value in pixel unit] Mobile screen size (Width, Height) in portrait-orientation
    screenSizeMobile: tuple[int, int] = (360, 800)  # Based on: https://gs.statcounter.com/screen-resolution-stats/mobile/worldwide
    # [Value in pixel unit] Tablet screen size (Width, Height) in portrait-orientation
    screenSizeTablet: tuple[int, int] = (768, 1024)  # Based on: https://gs.statcounter.com/screen-resolution-stats/tablet/worldwide
    # Change screen to landscape-orientation by swapping width and height
    landscapeOrientation: bool = False
    # How many times failed visit can be repeat. 0 value indicate no limit for failed visit repeat
    maxVisitRepeat: int = 0
    # Which visitStatus to execute from database
    visitStatus: const.status = const.status.PENDING
    # Modify torrc to include exit node selection
    setExitNode: bool = False
    # Parameter to set exit node. !IMPORTANT: Must be set when crawler.setExitNode is enable
    exitNodeParam: tuple[str] = ('country', '{us}')
    # Config for torrc from config.json
    torrc: dict[tuple] = {}
    # Preference for Tor Browser from config.json
    browserPreferences: dict[tuple] = {}


class data:
    """ Browsing data collection configurations """
    # Automatically create crawling data folder if not exist
    createDataFolder: bool = True
    # Remove log files from previous failed visit
    removeExistingLog: bool = False
    # Save webpage HTML file
    html: const.file = const.file.SAVE
    # Will open Developer Tools window (separate window) & collect HTTP Archive file
    har: const.file = const.file.SAVE
    # Take the visible webpage screenshot(.visible.png)
    screenshotVisible: const.file = const.file.SAVE
    # Take the full webpage screenshot (.full.png)
    screenshotFull: const.file = const.file.SKIP
    # Store the list of Tor Guard's IP Address
    saveKnownGuardList: bool = True
    # Store the list of available Tor circuits information
    saveCircuitList: bool = True
    # Default is 2. None for most compact representation and decrease file size
    jsonIndentation: int = 2
    # Store activity metadata (.act.json)
    activity: const.file = const.file.SAVE
    # Store webpage visit log (.visit.log)
    visitLog: const.file = const.file.REMOVE_SUCCEED
    # Store Tor Stem log (.stem.log)
    stemLog: const.file = const.file.REMOVE_SUCCEED
    # Log level for Tor Stem. Possible value: debug, info, notice, warn, and err. Refer: https://manpages.ubuntu.com/manpages/jammy/man1/tor.1.html
    stemLogLevel: str = 'notice'
    # Store Tor Browser Driver log (.tbd.log)
    tbdLog: const.file = const.file.REMOVE_SUCCEED
    # Log level for Tor Browser Driver. Possible value: 1 until 5. Refer: https://gitlab.torproject.org/tpo/applications/tor-browser/-/wikis/Hacking#enabling-debug-logs-in-extensions
    tbdLoglevel: int = 2
    # Generate SHA256 hash value on collected file
    fileChecksum: bool = True


class pcap:
    """ Packet capture configurations """
    # Enable the pcap capture features
    data: const.file = const.file.SAVE
    # Define the network interface for packet capturing
    networkInterface: str = 'eth0'
    # [Value in byte] Max dump file size for Dumpcap to run
    maxDumpSize: int = 40000
    # [Value in second] Max duration for Dumpcap to run, refer config.wait
    maxDumpDuration: int = wait.webpageVisitActivity - 90
    # [Value in second] Time to wait for Dumpcap to start
    startTimeout: float = 10.0
    # Remove packets that are unrelated to IPs in 'knownGuardList'
    filter: bool = True
    # Remove TCP payload/data
    removePayload: bool = False
    # Default localhost IP
    localhostIP: str = '127.0.0.1'
    # PCAP filtering rule
    filteringRule: str = 'tcp and not host {} and not tcp port 22 and not tcp port 20'.format(
        localhostIP)  # Based on https://github.com/webfp/tor-browser-crawler


class validate:
    """ Data validation configurations """
    # Check for webpage's URL
    webpageURL: dict[str, bool] = {
        'protocol': True,
        'subdomain': False,
        'domain': True,
        'suffix': False,
        'path': False,
    }
    # Check for error response webpage
    errorResponse: bool = True
    # Check for CAPTCHA or similar bots-blocker
    webpageCaptcha: bool = True
    # Check for Tor-denied webpage
    webpageDenied: bool = True
    # Minimum number of packets in the captured pcapng file
    minCapturedPackets: int = 50  # Based on Sirinam et al. (2018)
    # [Value in byte] Minimum file size for .html file.
    minSizeHTML: int = 0
    # [Value in byte] Minimum file size for .png file.
    minSizePNG: int = 1024 * 10  # Based on our testing, the generated PNG file is larger than this value unless it is a blank or empty screenshot
    # [Value in byte] Minimum file size for .har file.
    minSizeHAR: int = 0
    # [Value in byte] Minimum file size for .pcapng file.
    minSizePcap: int = 0
    # [Value in byte] Minimum file size for .visit.log file.
    minSizeVisitLog: int = 0
    # [Value in byte] Minimum file size for .stem.log file.
    minSizeStemLog: int = 0
    # [Value in byte] Minimum file size for .tbd.log file.
    minSizeTBDLog: int = 0


class cloud:
    """ Cloud upload configurations """
    # Enable data upload to the cloud
    enable: bool = False
    # [Directory Path] Cloud upload path. Please include the Rclone's remote cloud storage name
    uploadPath: str = ''
    # Append config.main.label and config.main.hostname into the config.cloud.uploadPath
    concatenateUploadPath: bool = True
    # Define how many completed webpage visits before cloud upload will be triggered. 0 values indicate that cloud upload will be only trigger after all visit items are completed.
    uploadBatch: int = 0
    # Delete local data file after uploaded to cloud
    deleteUploaded: bool = False
    # Enable database file to be copied to output folder and uploaded to cloud
    uploadDatabase: bool = True
    # Send notification on cloud upload failed
    notifyOnFailed: bool = True
    # Stop crawler visit when cloud upload failed
    stopCrawlingOnFailed: bool = True


class notification:
    """ Telegram notification configurations """
    # Enable Telegram notification using Telegram Bot API
    enable: bool = False
    # Telegram Bot Chat ID
    chatID: str = ""
    # Telegram Bot token
    token: str = ""
