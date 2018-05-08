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
echo '<!DOCTYPE html><html><head><meta http-equiv="Content-Type" content="text/html; charset=utf-8"><meta http-equiv="X-UA-Compatible" content="IE=edge"><meta name="viewport" content="width=device-width, initial-scale=1.0"></head><body>';
if (count($data) == 0) {
    echo "Geen resultaten";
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
	echo "Updating <a href=\"http://www.wikidata.org/wiki/$id\">$id</a> succeeded.<br>\r\n";
	$log->logytc(date("Y-m-d H:i T") . "\t$id\t" . $data[$i]['YouTube']['value'] . "\t$channelid\tSucceeded\r\n");
    }
    if (count($nonMainSnak) > 0) {
	$log->logNonMainSnakMail($nonMainSnak);
    }
}
?>
<?php if ((count($data) - count($nonMainSnak)) > 0) { ?><p>Finished updating</p> <?php } echo '</body></html>'; ?>
