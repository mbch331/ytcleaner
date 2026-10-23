<?php

/*
 * Copyright (C) 2018 Remko
 *
 * This program is free software: you can redistribute it and/or modify
 * it under the terms of the GNU General Public License as published by
 * the Free Software Foundation, either version 3 of the License, or
 * (at your option) any later version.
 *
 * This program is distributed in the hope that it will be useful,
 * but WITHOUT ANY WARRANTY; without even the implied warranty of
 * MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
 * GNU General Public License for more details.
 *
 * You should have received a copy of the GNU General Public License
 * along with this program.  If not, see <http://www.gnu.org/licenses/>.
 */

namespace Remko;

use Addwiki\Mediawiki\Api\Client\Action\ActionApi;
use Addwiki\Mediawiki\Api\Client\Action\Exception\UsageException as MwUsageException;
use Addwiki\Mediawiki\Api\Client\Auth\UserAndPassword;
use Addwiki\Mediawiki\DataModel\EditInfo;
use Addwiki\Mediawiki\DataModel\Revision;
use Addwiki\Wikibase\Api\WikibaseFactory;
use DataValues\Deserializers\DataValueDeserializer;
use DataValues\Serializers\DataValueSerializer;
use DataValues\StringValue;
use DOMDocument;
use function count;
use function is_array;
use function is_object;
use function is_string;
use Remko\External;
use Remko\Log;
use Wikibase\DataModel\Entity\Item;
use Wikibase\DataModel\Entity\PropertyId;
use Wikibase\DataModel\Snak\PropertyValueSnak;
use Wikibase\DataModel\Statement\Statement;

/**
 * Description of DataHandler
 *
 * @author Remko
 */
class DataHandler
{

    /**
     *
     * @var string
     */
    protected string $channelid = '';

    /**
     *
     * @var WikibaseFactory
     */
    protected WikibaseFactory $services;

    /**
     *
     * @var Editinfo
     */
    protected Editinfo $editinfo;

    /**
     *
     * @var External
     */
    protected External $external;

    /**
     *
     * @var Log
     */
    protected Log $log;

    /**
     *
     * @var DOMDocument
     */
    protected DOMDocument $domdocument;

    /**
     *
     * @var string
     */
    protected string $resultbody;

    /**
     * @var ActionApi
     */
    protected ActionApi $api;

    /**
     * @var int
     */
    private int $nonMainSnakCounter = 0;

    /** 
     * @var array
     */
    private array $nonMainSnak = [];

    /**
     * Enable debug logging (no output)
     *
     * @var bool
     */
    private bool $debug = true;

    /*
     * Constructor
     *
     * @var External external
     * @var MediaWikiApi api Wikidata Api connection
     * @var Log log Logmodule
     * @var Domdocument domdocument XML Domdocument
     * @return void
     *
     */
    public function __construct()
    {
        $this->external = new External();
        //$this->api = new MediawikiApi("https://www.wikidata.org/w/api.php");
        $this->log = new Log();
        $this->domdocument = new DOMDocument();
        $this->resultbody = '';
        libxml_use_internal_errors(true); //Otherwise loadHTML will fail on incorrect markup
    }

    /**
     * Parse the YouTube data and try to get a channel id out of it
     *
     * @param string $ytid
     * @return string channel id if found or else empty string
     */
    public function parseytdata($ytid = "")
    {
        $ytchannel = [];
        $ytmatch = preg_match("/UC[-_A-Za-z0-9]{21}[AQgw]/", $ytid, $ytchannel);
        if ($ytmatch != 0) { //Channel id already present in link
            $this->channelid = $ytchannel[0];
        } elseif (
            (preg_match(
                "/https?:\/\/(?:www\.)?youtube\.com\/watch/i",
                $ytid
            ) != 0) || preg_match('#watch\?#', $ytid) != 0
            || preg_match('#playlist\?#', $ytid) != 0
        ) {
            $this->channelid = ''; //Video or playlist instead of channel
        } else {
            $ytcheck = '';
            $linkCheck = preg_match("/https?:\/\/(?:www\.)?youtube\.com\/"
                . "(?:channel\/|user\/|c\/)?/i", $ytid);
            if ($linkCheck == 0) {
                $ytcheck = 'http://www.youtube.com/' . (str_replace('%2F', '/', urlencode($ytid))); //Turn it into an URL
            }
            if (filter_var($ytcheck, FILTER_VALIDATE_URL)) {
                $ytpage = $this->external->invokeURL($ytcheck);

                $this->debugLog(sprintf(
                    'YouTube fetch %s (len=%d) for %s',
                    is_string($ytpage) && !empty($ytpage) ? 'OK' : 'FAILED',
                    is_string($ytpage) ? strlen($ytpage) : 0,
                    $ytcheck
                ));
            }
            // elseif {
            //     $ytid = 'http://www.youtube.com/' . (str_replace('%2F', '/@', urlencode($ytid)));
            // }
            else {
                $ytpage = '';
            }
            $this->channelid = '';
            if (is_string($ytpage) && !empty($ytpage)) {
                $this->getChannelIdFromMetadata($ytpage);
            } else {
                $this->channelid = '';
            }
        }
        return $this->channelid;
    }

    /**
     * Parse the returned YouTube page and set the channel id from the metadata
     *
     * @param string $ytpage
     * @return void
     */
    protected function getChannelIdFromMetadata($ytpage)
    {
        $this->domdocument->loadHTML($ytpage);
        $metas = $this->domdocument->getElementsByTagName('meta');
        if ($metas->length === 0) {
            $this->channelid = '';
            return;
        }
        foreach ($metas as $meta) {
            if ($meta->getAttribute('property') == 'og:url') {
                $channelId = $meta->getAttribute('content');
                if (!empty($channelId)) {
                    $this->channelid = str_replace('https://www.youtube.com/channel/', '', $channelId);
                }
            }
        }
    }

    /**
     * Get the QID from the Entity url
     *
     * @param string $entity Full entity URL
     * @return string Parsed QID from the entity URL
     */
    public function getQidFromEntity($entity)
    {
        $value = preg_replace(
            '/https?:\/\/www\.wikidata\.org\/entity\//i',
            '',
            $entity
        ) ?? '';
        return $value;
    }

    /**
     *
     * @global string $wduser Username for Wikidata api
     * @global string $wdpass Password for Wikidata api
     * @param EditInfo $editinfo
     * @param string $qid Entity id for Wikidata
     * @param string $guid Guid: Specific revision of a property of an entity
     * @param string $channelid YouTube channel id
     * @param string $origin Original value
     * @param string $type What to do: update or remove
     * @return MwUsageException|null Error if any
     */
    public function updateWikidata(
        $editinfo,
        $qid,
        $guid,
        $channelid,
        $origin,
        $type = 'update'
    ): ?MwUsageException {
        global $wduser, $wdpass;
        require_once(__DIR__ . '/../includes/accountdata.inc');
        $auth = new UserAndPassword($wduser, $wdpass);
        $this->api = new ActionApi("https://www.wikidata.org/w/api.php", $auth);
        $dataValueClasses = ['unknown' => 'DataValues\UnknownValue', 'string' => 'DataValues\StringValue'];
        $this->editinfo = $editinfo;
        $this->services = new WikibaseFactory(
            $this->api,
            new DataValueDeserializer($dataValueClasses),
            new DataValueSerializer()
        );
        /** @var ?Revision $revision */
        $revision = $this->services->newRevisionGetter()->getFromId($qid);
        if (empty($revision)) {
            $this->log->logytc(date("Y-m-d H:i T") . "\t$qid\t$origin\t$channelid\tNo revision" . PHP_EOL);
            $this->resultbody .= '<p>No revision available for ' . $qid . '</p>' . PHP_EOL;
            return null;
        } else {
            /**
             * @var Item
             */
            $item = $revision->getContent()->getData();
            $statementList = $item->getStatements();
            $statement = $statementList->getByPropertyId(PropertyId::newFromNumber(2397));
            $mainStatement = $statement->getFirstStatementWithGuid($guid);
            if ($mainStatement == null) {
                return null;
            }
            $type == 'update' ? $resultToReturn = $this->updateStatement(
                $mainStatement,
                $channelid,
                $revision,
                $origin,
                $guid,
                $qid
            ) : $resultToReturn = $this->removeStatement($revision, $guid, $origin, $channelid);
            return $resultToReturn;
        }
    }

    /**
     *
     * @param Statement $mainStatement
     * @param string $channelid
     * @param Revision $revision
     * @param string $origin
     * @param string $guid
     * @param string $qid
     * @return ?MwUsageException Error if any
     */
    protected function updateStatement($mainStatement, $channelid, $revision, $origin, $guid, $qid): ?MwUsageException
    {
        $mainStatement->setMainSnak(new PropertyValueSnak(
            PropertyId::newFromNumber(2397),
            new StringValue($channelid)
        ));
        $return = $this->saveUpdatedSnak($revision, $qid, $origin, $channelid, $guid);
        return $return;
    }

    /**
     *
     * @param Revision $revision
     * @param string $guid
     * @param string $origin
     * @param string $channelid
     * @return ?MwUsageException Error if any
     */
    protected function removeStatement(
        Revision $revision,
        string $guid,
        string $origin,
        string $channelid
    ): ?MwUsageException {
        $qid = preg_replace('/\-([a-zA-Z0-9-])+$/', '', $guid) ?? '';
        try {
            $this->services->newStatementRemover()->remove($guid, $this->editinfo);
        } catch (MwUsageException $e) {
            if ($e->getMessage() === '⧼abusefilter-warning-68⧽') {
                $this->services->newStatementRemover()->remove($guid, $this->editinfo);
            } else {
                $message = json_decode($e->getMessage());
                $this->log->logytc(
                    date("Y-m-d H:i T") . "\t$qid\t$origin\t$channelid\t" .
                        (is_object($message) && property_exists($message, 'html') ? $message->html : $message)
                );
            }
        } catch (\Throwable $e) {
            $this->log->logytc(
                date("Y-m-d H:i T") . "\t$qid\t$origin\t$channelid\t" . $e->getMessage()
            );
        }
        // Explicit, always consistent with signature
        return $this->saveUpdatedSnak($revision, $qid, $origin, $channelid, $guid);
    }

    /**
     *
     * @param Revision $revision
     * @param string $qid
     * @param string $origin
     * @param string $channelid
     * @param string $guid
     * @return ?MwUsageException Error if any
     */
    protected function saveUpdatedSnak($revision, $qid, $origin, $channelid, $guid): ?MwUsageException
    {
        try {
            $this->services->newRevisionSaver()->save($revision, $this->editinfo);
            return null;
        } catch (MwUsageException $e) {
            $qid = preg_replace("/\-([a-zA-Z0-9-])+/i", "", $guid);
            $this->log->logytc(date("Y-m-d H:i T") . "\t$qid\t$origin\t$channelid\t" . $e->getMessage() . PHP_EOL);
            return $e;
        }
    }

    /**
     * Fetch data from Wikidata and return it as an array
     *
     * @param string $query The query to be executed
     * @return array Part of the decoded json as an array
     */
    public function fetchData($query = '')
    {
        $json = $this->external->invokeURL('https://query.wikidata.org/bigdata/namespace/wdq/'
            . 'sparql?query=' . urlencode($query) . '&format=json', true);
        if (is_string($json)) {
            $dataWikidata = json_decode($json, true);
            if (
                is_array($dataWikidata)
                && is_array($dataWikidata['results'])
                && isset($dataWikidata['results']['bindings'])

            ) {
                /**
                 * @var array
                 */
                $data = $dataWikidata['results']['bindings'];
            } else {
                $data = [[]];
            }
        } else {
            $data = [[]];
        }
        return $data;
    }

    /**
     *
     * @param string $query
     * @return string
     */
    public function parseData($query): string
    {
        $data = $this->fetchData($query);
        $this->nonMainSnakCounter = 0;
        $this->nonMainSnak = [];
        if ($data === []) {
            return "<p>Geen resultaten</p>";
        } else {
            foreach ($data as $row) {
                $this->processItem($row);
            }
            if (count($this->nonMainSnak) > 0) {
                $this->log->logNonMainSnakMail($this->nonMainSnak);
                $this->resultbody .= "<p>Found one or more P2397 links as reference and/or qualifier.</p>";
            }
        }

        if (count($data) > 0) {
            $this->resultbody .= "<p>Finished updating</p>";
        }
        return $this->resultbody;
    }

    /**
     * @param string $filename
     * 
     * @return string|null
     */
    public function processSparqlFile(string $filename): ?string
    {
        if (!is_readable($filename)) {
            return null;
        }

        $query = file_get_contents($filename);
        if ($query === false) {
            return null;
        }

        return $this->parseData($query);
    }

    /**
     * @param array $row
     * 
     * @return void
     */
    private function processItem(array $row): void
    {
        if (!array_key_exists('item', $row)) {
            $this->log->logytc(date("Y-m-d H:i T") . print_r($row, true) . "\r\n");
            return;
        }

        $id = $this->getQidFromEntity($row['item']['value']);

        $channelid = $this->resolveYouTubeChannelId($row);
        if ($channelid === null) {
            return;
        }

        if ($row['snak']['value'] != 'mainsnak') {
            $this->nonMainSnak[$this->nonMainSnakCounter]['item'] = $row['item']['value'];
            $this->nonMainSnak[$this->nonMainSnakCounter]['value'] = $channelid;
            $this->nonMainSnak[$this->nonMainSnakCounter]['type'] = $row['snak']['value'];
            $this->nonMainSnakCounter++;
            return;
        }

        $entity = $row['YouTubeEntity']['value'];
        $entity = str_replace(
            'http://www.wikidata.org/entity/statement/',
            '',
            $entity
        );

        $guid = preg_replace('/^(Q\d+)-/i', '$1$', $entity);

        $oldValue = $row['YouTube']['value'];

        if ($channelid !== '' && $channelid !== $oldValue) {
            $mode = 'update';
            $summary = 'Fixing invalid value for [[Property:P2397|P2397]]';
        } elseif ($channelid === '') {
            $mode = 'remove';
            $summary = 'Removing unfixable value from [[Property:P2397|P2397]]';
        } else {
            return;
        }

        $this->applyWikidataChange(
            $mode,
            $summary,
            $id,
            $guid,
            $channelid,
            $oldValue
        );
    }

    /**
     * Resolve and validate YouTube channel ID
     *
     * @param array $row
     * @return string|null  Correct channel ID, empty string for remove, null to skip item
     */
    private function resolveYouTubeChannelId(array $row): ?string
    {
        if (!isset($row['YouTube']['value'])) {
            return null;
        }

        // Unknown value (genid) or no value (wdno:) can't be fixed
        if ($row['YouTube']['type'] === 'uri') {
            return '';
        }

        // Hardcoded blacklist / known-bad value
        if ($row['YouTube']['value'] === "UCD4KovqgUQaPuRKOFyMyt") {
            return null;
        }

        return $this->parseytdata($row['YouTube']['value']);
    }

    /**
     * Apply a Wikidata change (update or remove) for property P2397
     *
     * @param string $mode       Action mode: 'update' or 'remove'
     * @param string $summary    Edit summary
     * @param string $id         Wikidata entity ID (Q-id or Lexeme ID)
     * @param mixed  $guid       Statement GUID
     * @param string $channelid  New YouTube channel ID (empty string for remove)
     * @param string $oldValue   Original YouTube channel value
     *
     * @return void
     */
    private function applyWikidataChange(
        string $mode,
        string $summary,
        string $id,
        $guid,
        string $channelid,
        string $oldValue
    ): void {
        $editinfo = new EditInfo($summary, false, true);

        if (is_string($guid) && substr($guid, 0, 1) !== "L") {
            $updateResult = $this->updateWikidata(
                $editinfo,
                $id,
                $guid,
                $channelid,
                $oldValue,
                $mode
            );

            if ($updateResult instanceof MwUsageException) {
                $errortext = $updateResult->getMessage();

                $this->resultbody .= "<p>Updating <a href=\"http://www.wikidata.org/wiki/$id\">"
                    . "$id</a> failed: '$errortext'.</p>";
            } else {
                $this->resultbody .= "<p>Updating <a href=\"http://www.wikidata.org/wiki/$id\">$id</a> succeeded.</p>";
            }
        } elseif (is_string($guid) && substr($guid, 0, 1) === "L") {
            $this->resultbody .= "<p>Updating <a href=\"http://www.wikidata.org/wiki/Lexeme:$id\">"
                . "$id</a> failed: Lexeme.</p>";
        } else {
            trigger_error('Guid is not a string: ' . print_r($guid, true));
        }
    }

    /**
     * Debug logger (safe for production)
     *
     * @param string $message
     * @return void
     */
    private function debugLog(string $message): void
    {
        if ($this->debug) {
            $this->log->logytc(
                date("Y-m-d H:i T") . "\tDEBUG\t" . $message . PHP_EOL
            );
        }
    }
}
