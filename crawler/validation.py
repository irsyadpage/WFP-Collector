############################################################
# Validate Collected Data From Crawling Activity
############################################################

import ntpath
import os
from scapy.all import PcapReader, wrpcap
from shutil import copyfile
import tldextract
from urllib.parse import urlparse

# Import project module
import constants as const
import configurations as config
from functions import *


def check_webpage_url(visitData):
    """ Check for webpage's url """

    # Parse URL using tldextract for comparison
    requestURL = tldextract.extract(visitData['url'])
    responseURL = tldextract.extract(visitData['pageUrl'])
    
    if 'suffix' in config.validate.webpageURL and config.validate.webpageURL['suffix'] == True and (requestURL.suffix != responseURL.suffix):
        return False
    elif 'domain' in config.validate.webpageURL and config.validate.webpageURL['domain'] == True and (requestURL.domain != responseURL.domain):
        return False
    elif 'subdomain' in config.validate.webpageURL and config.validate.webpageURL['subdomain'] == True and (requestURL.subdomain != responseURL.subdomain):
        return False

    # Parse URL using urlparse for comparison
    requestURL = urlparse(visitData['url'])
    responseURL = urlparse(visitData['pageUrl'])

    if 'protocol' in config.validate.webpageURL and config.validate.webpageURL['protocol'] == True and (requestURL.scheme != responseURL.scheme):
        return False
    elif 'path' in config.validate.webpageURL and config.validate.webpageURL['path'] == True and (requestURL.path != responseURL.path):
        return False

    # No URL error was found
    return True


def check_error_response(webpageContent, visitData):
    """ Check for webpage request that return error response """

    pageTitle = visitData['pageTitle'].lower()
    if "error" in pageTitle:
        return const.errorCause.ERROR_RESPONSE
    elif "not found" in pageTitle:
        return const.errorCause.ERROR_RESPONSE

    # No error response was found
    return True


def check_captcha_webpage(webpageContent, visitData):
    """ Check for captcha webpage """

    # Check page title for known captcha/blocked
    if "Attention Required! | Cloudflare" in visitData['pageTitle']:
        return const.captblock.CAPT_CLOUDFLARE
    elif "Captcha Challenge" in visitData['pageTitle']:
        return const.captblock.CAPT_HCAPTCHA
    elif "Captcha" in visitData['pageTitle']:
        return const.captblock.CAPT_IMUNIFY

    elif "Verify your identity" in visitData['pageTitle']:  # From walmart.com
        return const.captblock.CAPT_SPECIFIC

    elif visitData['url'].lower() in visitData['pageTitle'].lower():  # Google & Amazon - The title has the URL value
        return const.captblock.CAPT_SPECIFIC

    # No Captcha was found
    return True


def check_tor_blocked(webpageContent, visitData):
    """ Check for webpage that block Tor """

    pageTitle = visitData['pageTitle'].lower()

    if "access denied" in pageTitle:
        return const.errorCause.TOR_BLOCKED
    elif "blocked" in pageTitle:
        return const.errorCause.TOR_BLOCKED
    elif "forbidden" in pageTitle:
        return const.errorCause.TOR_BLOCKED

    # No Tor-Blocked was found
    return True


def validate_webpage_content(webpageFilePath, visitData):
    """ Handler for validate collected webpage data """

    # Check webpage file
    if os.stat(webpageFilePath).st_size == 0:
        raise ErrorFound(const.errorCause.HTML_EMPTY)

    # Read webpage file
    webpageFile = open(webpageFilePath, 'r')
    webpageContent = webpageFile.read()
    webpageFile.close()

    # Check for error response webpage
    if config.validate.errorResponse == True:
        checkStatus = check_error_response(webpageContent, visitData)
        if checkStatus != True:
            raise ErrorFound(checkStatus)

    # Check for captcha blocking content
    if config.validate.webpageCaptcha == True:
        checkStatus = check_captcha_webpage(webpageContent, visitData)
        if checkStatus != True:
            raise ErrorFound(checkStatus)

    # Check for Tor-blocked content
    if config.validate.webpageBlocked == True:
        checkStatus = check_tor_blocked(webpageContent, visitData)
        if checkStatus != True:
            raise ErrorFound(checkStatus)

    # Check webpage URL
    checkStatus = check_webpage_url(visitData)
    if checkStatus != True:
        raise ErrorFound(const.errorCause.URL_MISMATCH)
    

def filter_pcap_file(pcapFilePath, visitData):
    """ Filter PCAP file """

    if os.path.isfile(pcapFilePath):
        visitData['pcapRawSize'] = os.path.getsize(pcapFilePath)

        # Save raw pcap
        if config.pcap.saveRaw == True:
            pcapRaw = os.path.splitext(pcapFilePath)[0] + '.raw.pcapng'
            copyfile(pcapFilePath, pcapRaw)

        # Read and filter pcap
        pcapFiltered = []
        with PcapReader(pcapFilePath) as pcapReader:
            for packet in pcapReader:
                if 'TCP' in packet:
                    ip = packet.payload
                    if ip.dst in visitData['guardList'] or ip.src in visitData['guardList']:
                        # Remove TCP payload
                        if config.pcap.removePayload == True:
                            tcp = ip.payload
                            tcp.remove_payload()

                        pcapFiltered.append(packet)
        wrpcap(pcapFilePath, pcapFiltered)

        visitData['pcapSize'] = os.path.getsize(pcapFilePath)
    else:
        raise ErrorFound(const.errorCause.DUMPCAP_MISSING_FILE)


def check_pcap_packet_count(LOG, pcapFilePath):
    """ Check number of packet captured and raise error if smaller than minimum packet count requirement """

    if os.path.isfile(pcapFilePath):
        packetCount = 0
        with PcapReader(pcapFilePath) as pcapReader:
            for packet in pcapReader:
                packetCount += 1

        if packetCount < config.validate.minCapturedPackets:
            LOG.error("{}: Captured packets ({}) is lower than {}".format(
                const.errorCause.MIN_PACKET_COUNT, packetCount, config.validate.minCapturedPackets))
            raise ErrorFound(const.errorCause.MIN_PACKET_COUNT)
    else:
        raise ErrorFound(const.errorCause.DUMPCAP_MISSING_FILE)


def check_file_size(LOG, filePath, fileConfig, minimumSize, missingError=False):
    """ Check the collected file's size and raise error if smaller than minimum size requirement """

    if fileConfig == const.file.SKIP:
        # Skip check for non-collected data file.
        return

    fileName = ntpath.basename(filePath)
    if os.path.isfile(filePath):
        # Compare the minimum size
        if os.stat(filePath).st_size < minimumSize:
            LOG.error("{}: {} is smaller than {} bytes".format(const.errorCause.MIN_FILE_SIZE, fileName, minimumSize))
            raise ErrorFound(const.errorCause.MIN_FILE_SIZE)

    else:  # File not exist
        if missingError == True:
            LOG.error("{}: {}".format(const.errorCause.MISSING_COLLECTED_FILE, fileName))
            raise ErrorFound(const.errorCause.MISSING_COLLECTED_FILE)
