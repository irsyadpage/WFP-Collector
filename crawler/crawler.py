############################################################
# Manage Crawling Activity Execution
############################################################

import time
import json
import os
import multiprocessing
import tempfile
import copy
import atexit
from stem.control import Controller
from tbselenium.tbdriver import TorBrowserDriver
from tbselenium.utils import start_xvfb, stop_xvfb, launch_tbb_tor_with_stem
import tbselenium.common as cm
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.firefox.options import Options
from selenium.webdriver.common.action_chains import ActionChains

# Import project module
from functions import *
from validation import *
from uploaderNotifier import *


def execute_webpage_visit_activity(visitData, shareDict):
    """ Execute webpage visit activity """

    # Create activity log file and start logging
    # LOG is for debugging when activity is crashed and activity failed to be written on permanent storage
    LOG = create_logger(shareDict[const.share.PATH]['visit'], 'VISIT')
    LOG.info('[VISIT_START]')

    # Enclose all webpage visit activity inside try-catch
    try:

        # -> Setup STEM
        LOG.info('[SETUP_STEM]')
        # Define default Tor configuration file
        torrc = {'ControlPort': str(cm.STEM_CONTROL_PORT),
                 'SOCKSPort': str(cm.STEM_SOCKS_PORT),
                 'DataDirectory': tempfile.mkdtemp(),
                 'Log': '{} file '.format(config.data.stemLogLevel) + shareDict[const.share.PATH]['stem']
                 }
        # Check for set exit node
        if config.crawler.setExitNode == True:
            torrc = set_exit_node(torrc)

        # Set custom torrc value
        for key in config.crawler.torrc:
            torrc[key] = config.crawler.torrc[key]

        # Initiate stem
        visitData['timeStemStart'] = get_timestamp(True)
        torProcess = launch_tbb_tor_with_stem(tbb_path=config.path.browser, torrc=torrc)
        visitData['timeStemStarted'] = get_timestamp(True)

        # -> Setup Driver
        LOG.info('[START_DRIVER]')
        # Define preferences for TBDriver (loglevel)
        browserPreferences = {'extensions.torbutton.loglevel': int(
            config.data.tbdLoglevel), 'extensions.torlauncher.loglevel': int(config.data.tbdLoglevel)}

        # Trigger DevTools (for HAR Export Trigger)
        browserOptions = Options()
        if config.data.har != const.file.SKIP:
            browserOptions.add_argument("-devtools")
            browserPreferences['devtools.toolbox.selectedTool'] = 'netmonitor'  # Ensure DevTools is in network-tab
            browserPreferences['devtools.toolbox.host'] = 'window'  # Ensure DevTools is in separate window

        # Mobile / Tablet preferences
        if visitData['mode'] == const.mode.MOBILE or visitData['mode'] == const.mode.TABLET:
            LOG.info('[{}_MODE]'.format(visitData['mode'].upper()))
            browserPreferences['devtools.responsive.userAgent'] = config.crawler.mobileUserAgent

            if visitData['mode'] == const.mode.MOBILE:  # Mobile screen
                browserPreferences['devtools.responsive.viewport.width'] = config.crawler.screenSizeMobile[0]
                browserPreferences['devtools.responsive.viewport.height'] = config.crawler.screenSizeMobile[1]

            elif visitData['mode'] == const.mode.TABLET:  # Tablet screen
                browserPreferences['devtools.responsive.viewport.width'] = config.crawler.screenSizeTablet[0]
                browserPreferences['devtools.responsive.viewport.height'] = config.crawler.screenSizeTablet[1]

        # Set custom torrc value
        for key in config.crawler.browserPreferences:
            browserPreferences[key] = config.crawler.browserPreferences[key]

        # Setup selenium driver
        visitData['timeBrowserStart'] = get_timestamp(True)
        driver = TorBrowserDriver(tbb_path=config.path.browser, executable_path=config.path.gecko, tor_cfg=cm.USE_STEM,
                                  pref_dict=browserPreferences, tbb_logfile_path=shareDict[const.share.PATH]['tbd'], options=browserOptions)
        visitData['timeBrowserStarted'] = get_timestamp(True)

        # -> Set browser window size
        LOG.info('[RESIZE_BROWSER]')
        if visitData['mode'] == const.mode.MOBILE or visitData['mode'] == const.mode.TABLET:
            # Toggling Responsive Design Mode
            with driver.context(driver.CONTEXT_CHROME):
                LOG.info('[TOGGLING_RESPONSIVE]')
                ActionChains(driver).key_down(Keys.CONTROL).key_down(Keys.SHIFT).send_keys(
                    "m").key_up(Keys.CONTROL).key_up(Keys.SHIFT).perform()

        else:  # Desktop screen
            driver.set_window_size(config.crawler.screenSizeDesktop[0], config.crawler.screenSizeDesktop[1])

        # -> Wait to ensure window sized correctly
        LOG.info('[SLEEP_RESIZE]')
        time.sleep(config.wait.windowResize)

        # -> Run Dumpcap
        if config.pcap.data != const.file.SKIP:
            LOG.info('[START_DUMPCAP]')
            dumpcapProcess = start_dumpcap_process(shareDict[const.share.PATH]['pcap'])

        # -> Get target webpage
        LOG.info('[VISIT_WEBPAGE]')
        visitData['timePageBrowse'] = get_timestamp(True)
        driver.load_url(visitData['url'])
        visitData['timePageBrowsed'] = get_timestamp(True)

        # -> Wait for any additional / extra webpage content loading
        LOG.info('[SLEEP_AFTER]')
        time.sleep(config.wait.afterWebpageLoad)
        # -> Save circuit info

        LOG.info('[SAVE_CIRCUIT]')
        with Controller.from_port(port=cm.STEM_CONTROL_PORT) as controller:
            controller.authenticate()
            LOG.info('[CTRL_AUTHENTICATED]')

            # Get known guard list
            visitData['knownGuardList'] = []
            for routerStatus in controller.get_network_statuses():
                if 'Guard' in routerStatus.flags:
                    if routerStatus.address not in visitData['knownGuardList']:
                        visitData['knownGuardList'].append(routerStatus.address)

            # Get information on currently available Tor Circuits
            visitData['circuitList'] = {}
            for circuit in controller.get_circuits():
                circuitInfo = {
                    'purpose': circuit.purpose,
                    'status': circuit.status,
                    'path': []
                }
                for index, entry in enumerate(circuit.path):
                    fingerprint, nickname = entry
                    try:
                        ipAddress = controller.get_network_status(fingerprint).address
                    except Exception as error:
                        LOG.warning('[FAILED_GET_NETWORK_STATUS]{}'.format(error))
                        ipAddress = "n/a"

                    circuitInfo['path'].append([fingerprint, nickname, ipAddress])

                visitData['circuitList'][circuit.id] = circuitInfo

        # Save information
        LOG.info('[SAVE_URL]')
        visitData['pageUrl'] = driver.current_url
        visitData['pageTitle'] = driver.title

        LOG.info('[SAVE_HTML]')
        writeToFile(shareDict[const.share.PATH]['html'], driver.page_source)

        # -> Save HAR file
        if config.data.har != const.file.SKIP:
            LOG.info('[EXPORT_HAR]')
            harData = driver.execute_script("HAR_TEXT = HAR.triggerExport().then( result => { return result;}); return HAR_TEXT;")
            LOG.info('[SAVE_HAR]')
            # Put result under 'log' key to ensure Firefox able to read it later.
            writeToFile(shareDict[const.share.PATH]['har'], json.dumps({'log': harData}, indent=config.data.jsonIndentation))

        # -> Stop Dumpcap
        if config.pcap.data != const.file.SKIP:
            # Kill all dumpcap's child and main processes
            LOG.info('[TERMINATE_DUMPCAP]')
            stop_dumpcap_process(dumpcapProcess)

        # -> Save screenshot
        if config.data.screenshotVisible != const.file.SKIP:
            LOG.info('[SAVE_SCREENSHOT_VISIBLE]')
            driver.get_screenshot_as_file(shareDict[const.share.PATH]['ssVisible'])
        if config.data.screenshotFull != const.file.SKIP:
            LOG.info('[SAVE_SCREENSHOT_FULL]')
            driver.get_full_page_screenshot_as_file(shareDict[const.share.PATH]['ssFull'])

        # -> Quit browser
        LOG.info('[QUIT_BROWSER]')
        visitData['timeBrowserQuit'] = get_timestamp(True)
        driver.quit()

        # -> Terminate Tor process
        LOG.info('[TERMINATE_TOR]')
        torProcess.kill()

        # -> Webpage webpage visit activity completed
        LOG.info('[VISIT_COMPLETED]')

        # Add visitData to shareDict for later validation (this is reference copy)
        shareDict[const.share.DATA] = visitData

        # -> Update webpage visit status
        shareDict[const.share.STATUS] = const.status.SUCCEED

    except ErrorFound as error:  # Catch error that explicitly raised
        LOG.error('[VISIT_ERROR]', exc_info=True)
        shareDict[const.share.STATUS] = const.status.FAILED  # Update webpage visit status
        shareDict[const.share.CAUSE] = str(error)  # Save failed cause
    except Exception as error:
        LOG.error('[VISIT_EXCEPTION]', exc_info=True)
        shareDict[const.share.STATUS] = const.status.FAILED  # Update webpage visit status


def manage_crawling_activity():
    """ Manage the crawling activity of visiting each webpage in the database """

    # Create logger for crawling activity
    LOG = create_logger(os.path.join(config.path.output, config.main.crawlerLogFilename), 'CRAWLER')

    try:
        LOG.info('[START_CRAWLER]')

        # -> Read database
        LOG.info('[READ_DB]')
        database, query = get_database_query(config.path.database)
        visitCounter, visitDatabase = read_visit_database(database, query, True)

        LOG.info('[VISIT_COUNTER] -> ' + str(visitCounter))
        LOG.info('[VISIT_TARGET] -> ' + config.crawler.visitStatus)

        # Crawling information data (use for notification and remote management)
        crawlingInfo = const.crawlingInfo()
        crawlingInfo.label = config.main.label
        crawlingInfo.hostname = config.main.hostname
        crawlingInfo.visitDatabasePath = config.path.database
        crawlingInfo.outputPath = config.path.output
        crawlingInfo.uploadPath = config.cloud.uploadPath
        crawlingInfo.visitCounter = visitCounter
        crawlingInfo.visitStatus = config.crawler.visitStatus
        crawlingInfo.visitAvailable = visitCounter[config.crawler.visitStatus]
        crawlingInfo.visitCurrent = 0
        crawlingInfo.lastUpdate = get_timestamp()
        crawlingInfoFile = os.path.join(config.path.output, config.main.crawlerStatusFilename)

        # Enable notification when crawling activity completed
        if config.notification.enable == True:
            atexit.register(notify_crawler_ended, crawlingInfo)

        # -> Check if there available visit
        if crawlingInfo.visitAvailable > 0:

            # Start the virtual display if enable
            if config.crawler.useVirtualDisplay == True:
                LOG.info('[START_VIRTUAL]')
                xvfb_display = start_xvfb(1920, 1080)

            # Change screen orientation to landscape
            if config.crawler.landscapeOrientation == True:
                config.crawler.screenSizeDesktop = tuple(reversed(config.crawler.screenSizeDesktop))
                config.crawler.screenSizeMobile = tuple(reversed(config.crawler.screenSizeMobile))
                config.crawler.screenSizeTablet = tuple(reversed(config.crawler.screenSizeTablet))

            # Loop through the visit database
            for visitData in visitDatabase[config.crawler.visitStatus]:

                # Phase 0 - Updating Crawling Activity Information ################################################################################
                # Skip database read if it is the first round, since there is no update
                if crawlingInfo.visitCurrent != 0:
                    crawlingInfo.visitCounter = read_visit_database(database, query)
                    LOG.info('[VISIT_COUNTER] -> ' + str(crawlingInfo.visitCounter))

                # Update crawling activity information
                crawlingInfo.visitCurrent += 1
                crawlingInfo.lastUpdate = get_timestamp()
                LOG.info("[CURRENT_VISIT] ({}/{}) -> {}".format(crawlingInfo.visitCurrent, crawlingInfo.visitAvailable, visitData))

                # Write crawling activity information
                if config.crawler.writeActivityInformation == True:
                    writeToFile(crawlingInfoFile, json.dumps(crawlingInfoToDictionary(crawlingInfo)))

                # Phase 1 - Pre-Visit Check ################################################################################
                # Check to skip failed visit repeat if repeated more than maxVisitRepeat
                if visitData['status'] == const.status.FAILED and config.crawler.maxVisitRepeat > 0 and len(visitData['records']) > config.crawler.maxVisitRepeat:
                    print('SKIP_VISIT -> ' + visitData['name'])
                    continue
                else:
                    visitData['timeStemStart'] = visitStartTimestamp = get_timestamp(True)

                # Pre-process collected files if existed
                # Define filepath
                filePathList = {
                    'act': os.path.join(config.path.output, visitData['name'] + '.act.json'),  # Webpage visit activity metadata
                    'visit': os.path.join(config.path.output, visitData['name'] + '.visit.log'),  # Log file for this webpage visit activity
                    'tbd': os.path.join(config.path.output, visitData['name'] + '.tbd.log'),  # Log file from TBDriver
                    'stem': os.path.join(config.path.output, visitData['name'] + '.stem.log'),  # Log file from STEM
                    'html': os.path.join(config.path.output, visitData['name'] + '.html'),  # Webpage HTML file
                    'har': os.path.join(config.path.output, visitData['name'] + '.har'),  # Webpage HAR file,
                    'ssVisible': os.path.join(config.path.output, visitData['name'] + '.visible.png'),  # Visible Webpage screenshot
                    'ssFull': os.path.join(config.path.output, visitData['name'] + '.full.png'),  # Full Webpage screenshot
                    'pcap': os.path.join(config.path.output, visitData['name'] + '.pcapng')  # PCAP file
                }

                # Pre-process existing file from previous failed visit
                process_existing_file(LOG, filePathList)

                # Phase 2 - Execute Activity Thread ################################################################################
                # -> Setup dictionary (shared variable) to read crawling status
                procManager = multiprocessing.Manager()
                shareDict = procManager.dict()
                shareDict[const.share.STATUS] = const.status.PENDING  # Initialize dictionary
                shareDict[const.share.PATH] = filePathList
                # -> Execute crawling activity
                executer = multiprocessing.Process(target=execute_webpage_visit_activity,
                                                   name="execute_crawl", args=(visitData, shareDict))
                executer.start()
                executer.join(config.wait.webpageVisitActivity)

                # -> The executor process should be terminated at this point
                executerStillAlive = False

                # -> Terminate the executer process if alive
                LOG.info('[CLEAN_THREAD]')
                if executer.is_alive():
                    executerStillAlive = True
                    executer.kill()  # Terminate child process
                    executer.join()  # Cleanup

                # -> Kill Tor, geckodriver & dumpcap running application
                LOG.info('[CLEAN_APP]')
                aliveApplicationCounter = kill_alive_process()

                # -> Check for unexpected alive application when the crawlingStatus supposed to be completed
                if shareDict[const.share.STATUS] == const.status.SUCCEED:
                    # Check for alive application
                    if aliveApplicationCounter > 0:  # There is alive application
                        LOG.warning('[VISIT_UNSTABLE] -> Alive application: ' + str(aliveApplicationCounter))
                        shareDict[const.share.STATUS] == const.status.FAILED
                        shareDict[const.share.CAUSE] = const.error.ALIVE_APP

                    # Check for executor status
                    if executerStillAlive == True:  # The executor process still alive
                        LOG.warning('[VISIT_UNSTABLE] -> Alive executer')
                        shareDict[const.share.STATUS] == const.status.FAILED
                        shareDict[const.share.CAUSE] = const.error.ALIVE_EXECUTER if aliveApplicationCounter > 0 else const.error.ALIVE_APP_EXECUTER

                else:  # Executer thread ended abruptly due to timeout (config.wait.webpageVisitActivity) before able to set status as SUCCEED
                    shareDict[const.share.STATUS] == const.status.FAILED
                    shareDict[const.share.CAUSE] = const.error.WAIT_ENDED

                # Phase 3 - Filter and Validate Collected Data ################################################################################

                # -> Proceed only on successful visit
                if shareDict[const.share.STATUS] == const.status.SUCCEED:
                    try:
                        # -> Copy shareDict so it is mutable without sync: https://docs.python.org/3/library/multiprocessing.html#proxy-objects
                        visitData = copy.deepcopy(shareDict[const.share.DATA])

                        # -> Check and filter pcap file
                        if config.pcap.data != const.file.SKIP and config.pcap.filter == True:
                            LOG.info('[FILTER_DUMPCAP]')
                            filter_pcap_file(shareDict[const.share.PATH]['pcap'], visitData)

                        # -> Check if Webpage is empty, tor-denied or behind CAPTCHA-related page
                        LOG.info('[VALIDATE_WEBPAGE]')
                        validate_webpage_content(shareDict[const.share.PATH]['html'], visitData)

                        # -> Check captured packets count (after pcap filtered)
                        check_pcap_packet_count(LOG, shareDict[const.share.PATH]['pcap'])

                        # -> Check collected file minimum size
                        check_file_size(LOG, shareDict[const.share.PATH]['html'], config.data.html, config.validate.minSizeHTML)
                        check_file_size(LOG, shareDict[const.share.PATH]['ssVisible'],
                                        config.data.screenshotVisible, config.validate.minSizePNG)
                        check_file_size(LOG, shareDict[const.share.PATH]['ssFull'],
                                        config.data.screenshotFull, config.validate.minSizePNG)
                        check_file_size(LOG, shareDict[const.share.PATH]['har'], config.data.har, config.validate.minSizeHAR)
                        check_file_size(LOG, shareDict[const.share.PATH]['pcap'], config.pcap.data, config.validate.minSizePcap)
                        check_file_size(LOG, shareDict[const.share.PATH]['visit'],
                                        config.data.visitLog, config.validate.minSizeVisitLog)
                        check_file_size(LOG, shareDict[const.share.PATH]['stem'],
                                        config.data.stemLog, config.validate.minSizeStemLog)
                        check_file_size(LOG, shareDict[const.share.PATH]['tbd'],
                                        config.data.tbdLog, config.validate.minSizeTBDLog)

                    except ErrorFound as error:  # Catch error that explicitly raised
                        LOG.error('[VALIDATION_FAILED]', exc_info=True)
                        shareDict[const.share.STATUS] = const.status.FAILED
                        shareDict[const.share.CAUSE] = str(error)
                    except Exception as error:
                        LOG.error('[VALIDATION_EXCEPTION]', exc_info=True)
                        shareDict[const.share.STATUS] = const.status.FAILED  # Update crawling status without failed cause

                # Phase 4 - Post-processing Collected Data & File ################################################################################
                try:
                    # -> Remove the Tor Guard list and Tor Circuit list
                    if config.data.saveKnownGuardList != True and 'knownGuardList' in visitData:
                        del visitData['knownGuardList']
                    if config.data.saveCircuitList != True and 'circuitList' in visitData:
                        del visitData['circuitList']

                    # -> Remove unnecessary data
                    if 'status' in visitData:
                        del visitData['status']

                    # -> Generate checksum on collected file (before deletion or compression)
                    if config.data.fileChecksum == True:
                        LOG.info('[GENERATE_SHA256]')
                        visitData['sha256'] = generate_file_checksum(shareDict[const.share.PATH])

                    LOG.info('[POST_PROCESS_FILE]')
                    # Process .html
                    process_collected_file(LOG, shareDict[const.share.PATH]['html'],
                                           config.data.html, shareDict[const.share.STATUS])
                    # Process .stem.log
                    process_collected_file(LOG, shareDict[const.share.PATH]['stem'],
                                           config.data.stemLog, shareDict[const.share.STATUS])
                    # Process .tbd.log
                    process_collected_file(LOG, shareDict[const.share.PATH]['tbd'],
                                           config.data.tbdLog, shareDict[const.share.STATUS])
                    # Process .har
                    process_collected_file(LOG, shareDict[const.share.PATH]['har'],
                                           config.data.har, shareDict[const.share.STATUS])
                    # Process .pcapng
                    process_collected_file(LOG, shareDict[const.share.PATH]['pcap'],
                                           config.pcap.data, shareDict[const.share.STATUS])
                    # Process .visible.png
                    process_collected_file(LOG, shareDict[const.share.PATH]['ssVisible'],
                                           config.data.screenshotVisible, shareDict[const.share.STATUS])
                    # Process .full.png
                    process_collected_file(LOG, shareDict[const.share.PATH]['ssFull'],
                                           config.data.screenshotFull, shareDict[const.share.STATUS])
                    
                    # -> Get failed cause if visit failed (before post-process the .visit.log file)
                    if shareDict[const.share.STATUS] != const.status.SUCCEED:
                        # Get failed cause if available
                        if const.share.CAUSE in shareDict:
                            visitData['failed'] = shareDict[const.share.CAUSE]
                        else:
                            # Read last text from .visit.log and record it as failed cause
                            visitData['failed'] = read_last_visit_log(shareDict[const.share.PATH]['visit'])

                    # Process .visit.log
                    process_collected_file(LOG, shareDict[const.share.PATH]['visit'],
                                           config.data.visitLog, shareDict[const.share.STATUS])

                except Exception as error:
                    LOG.error('[POST_PROCESSING_ERROR]', exc_info=True)
                    visitData['errorPostProcessing'] = str(error)

                # Phase 5 - Update Database & Write Activity Log File ################################################################################

                LOG.info('[UPDATE_DATABASE]')
                # -> Check the crawling activity status
                if shareDict[const.share.STATUS] == const.status.SUCCEED:  # Webpage visit activity is successful
                    LOG.info('[VISIT_FINISHED]')
                    database.update({'status': const.status.SUCCEED}, query.name == visitData['name'])

                else:  # Webpage visit activity failed
                    LOG.warning('[VISIT_FAILED]')
                    database.update({'status': const.status.FAILED}, query.name == visitData['name'])

                    # Update error records
                    append_visit_records(database, query, visitData['name'], visitStartTimestamp, visitData['failed'])

                # -> Save activity json file
                LOG.info('[SAVE_ACTIVITY]')
                writeToFile(shareDict[const.share.PATH]['act'], json.dumps(visitData, indent=config.data.jsonIndentation))
                
                try:
                    # Process .act.json
                    process_collected_file(LOG, shareDict[const.share.PATH]['act'], config.data.activity, shareDict[const.share.STATUS])
                except Exception as error:
                    LOG.error('[POST_PROCESSING_METADATA_ERROR:]{}'.format(error), exc_info=True)

                # Phase 6 - Upload To Cloud ################################################################################

                # Check if cloud enable
                if config.cloud.enable == True and config.cloud.uploadBatch != 0:
                    # Check if this is the round to upload
                    if (crawlingInfo.visitCurrent % int(config.cloud.uploadBatch)) == 0:
                        LOG.info('[UPLOADING_DATA]')
                        upload_data()

                # -> Wait before next fetch (skip in testing mode)
                if config.main.test != True:
                    LOG.info('[SLEEP_NEXT]')
                    time.sleep(config.wait.beforeNextVisit)

            # End of activity iteration ------------
            # Uploading data
            if config.cloud.enable == True:
                LOG.info('[FINAL_UPLOADING_DATA]')
                upload_data()

            # Update crawling activity information
            crawlingInfo.isCrawlerEnded = True
            crawlingInfo.visitCounter = read_visit_database(database, query)
            crawlingInfo.lastUpdate = get_timestamp()
            LOG.info('[FINAL_VISIT_COUNTER] -> ' + str(crawlingInfo.visitCounter))

            # Write crawling activity information
            if config.crawler.writeActivityInformation == True:
                writeToFile(crawlingInfoFile, json.dumps(crawlingInfoToDictionary(crawlingInfo)))

            # Stop virtual display if enable
            if config.crawler.useVirtualDisplay == True:
                LOG.info('[STOP_VIRTUAL]')
                stop_xvfb(xvfb_display)

            LOG.info('[STOP_CRAWLER]')
        else:  # No visit data for processing
            LOG.info('[NO_VISIT_AVAILABLE] -> QUIT')

    except Exception as error:
        LOG.error('[EXCEPTION_CRAWLER]', exc_info=True)


if __name__ == '__main__':
    print("Please run crawling activity from 'run.py' file.")
