<?php

use Mediawiki\DataModel\EditInfo;
use Remko\DataHandler;
use Remko\External;
use Remko\Log;

require_once( __DIR__ . '/header.inc');
require_once( __DIR__ . '/disallow.php');
require_once( __DIR__ . "/../vendor/autoload.php" );

$log = new Log();
$external = new External();

$nonMainSnak = []; //Empty array for adding non mainsnakdata
$nonMainSnakCounter = 0; //Start with 0;

$file = fopen('includes/ytquery.sparql', 'r');
$query = fread($file, filesize('includes/ytquery.sparql'));
fclose($file);

$data = $external->fetchData($query);
$resultbody = "";
if (count($data) == 0) {
    $resultbody .= "<p>Geen resultaten</p>";
} else {
    for ($i = 0; $i < count($data); $i++) {
	$datahandler = new DataHandler();
	$id = $datahandler->getQidFromEntity($data[$i]['item']['value']);
	$channelid = $datahandler->parseytdata($data[$i]['YouTube']['value'], $external);
	if ($data[$i]['snak']['value'] != 'mainsnak') { // Need to build handler for ref and qualifier
	    $nonMainSnak[$nonMainSnakCounter]['item'] = $data[$i]['item']['value'];
	    $nonMainSnak[$nonMainSnakCounter]['value'] = $channelid;
	    $nonMainSnak[$nonMainSnakCounter]['type'] = $data[$i]['snak']['value'];
	    $nonMainSnakCounter++;
	    continue;
	}
	$guid = preg_replace("/Q(\d+)-/i", "Q$1\$", str_replace('http://www.wikidata.org/entity/statement/', '', $data[$i]['YouTubeEntity']['value']));
	if ($channelid != '' && $channelid != $data[$i]['YouTube']['value']) {
	    $editinfo = new EditInfo($summary = 'Fixing invalid value for [[Property:P2397|P2397]]', $minor = false, $bot = true);
	    if (gettype($datahandler->updateWikidata($editinfo, $id, $guid, $channelid, $data[$i]['YouTube']['value'], 'update')) == 'object') {
		continue;
	    }
	} elseif ($channelid == '') {
	    $editinfo = new EditInfo($summary = 'Removing unfixable value from [[Property:P2397|P2397]]', $minor = false, $bot = true);
	    if (gettype($datahandler->updateWikidata($editinfo, $id, $guid, $channelid, $data[$i]['YouTube']['value'], 'remove')) == 'object') {
		continue;
	    }
	}
	$resultbody .= "<p>Updating <a href=\"http://www.wikidata.org/wiki/$id\">$id</a> succeeded.</p>";
	$log->logytc(date("Y-m-d H:i T") . "\t$id\t" . $data[$i]['YouTube']['value'] . "\t$channelid\tSucceeded\r\n");
    }
    if (count($nonMainSnak) > 0) {
	$log->logNonMainSnakMail($nonMainSnak);
	$resultbody .= "Found one or more P2397 links as reference and/or qualifier.";
    }
}
?>
<?php

if ((count($data) - count($nonMainSnak)) > 0) {
    $resultbody .= "<p>Finished updating</p>";
}
$log->logResult($resultbody);
?>
