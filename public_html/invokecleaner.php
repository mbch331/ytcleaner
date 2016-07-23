<?php
use Mediawiki\Api\MediawikiApi;
use Mediawiki\Api\ApiUser;
use Wikibase\Api\WikibaseFactory;
use Mediawiki\DataModel\Revision;
use Wikibase\DataModel\ItemContent;
use Wikibase\DataModel\Snak\PropertyValueSnak;
use Wikibase\DataModel\Entity\PropertyId;
use DataValues\StringValue;
use Mediawiki\Api\UsageException;

require_once( __DIR__ .'/header.inc');
require_once( __DIR__ .'/../include/accountdata.inc');
require_once( __DIR__ .'/disallow.php');
require_once( __DIR__ . "/vendor/autoload.php" );

?>
<!doctype HTML>
<html>
<head>
<meta charset="UTF-8">
<title>YouTube Channel ID cleaner for Wikidata - Scriptresults</title>
<meta name="description" content="Simple PHP script that uses Wikidata SPARQL to find incorrect values for Wikidata property P2397 and checkes the Google YouTube API to check for the correct values and accordingly updates Wikidata using the Wikidata API">
<meta name="robots" content="noindex,nofollow">
</head>
<body>
<h1>YouTube Channel ID cleaner for Wikidata - The results</h1>
<p><?php
function logytc($text)
{
	try 
	{
		$file=fopen('ytcleaner.tsv','a+');
		fwrite($file,$text);
	}
	catch (Exception $e)
	{
		trigger_error($e->getMessage());
	}
}
function invokeURL ($url, $trans=FALSE,$post=0,$close=TRUE,$postdata="")
{
	$ch = curl_init();
	curl_setopt($ch, CURLOPT_URL, $url);
	curl_setopt($ch, CURLOPT_HEADER, 0);
	curl_setopt($ch, CURLOPT_RETURNTRANSFER, $trans);
	curl_setopt($ch, CURLOPT_POST, $post);
	curl_setopt($ch, CURLOPT_USERAGENT, 'Mbch/0.1');
        curl_setopt ($ch, CURLOPT_COOKIEFILE, 'cookiefile.tmp');
        curl_setopt ($ch, CURLOPT_COOKIEJAR, 'cookiefile.tmp');
	if($post==1)
	{
		curl_setopt($ch, CURLOPT_POSTFIELDS, $postdata);
	}
	$jsontext=curl_exec($ch);
	if (!$jsontext)
	{
		if(curl_errno($ch)==3)
		{
			trigger_error(curl_error($ch).": $url");

		}
		trigger_error(curl_error($ch));
	}
	else
	{
		return $jsontext;
	}
	if ($close)
	{
		curl_close($ch);
	}
}
function checkYouTube($userid,&$key)
{
	$url="https://www.googleapis.com/youtube/v3/channels?part=id&forUsername=$userid&fields=items%2Fid&key=$key";
	$jsonres=invokeURL($url,TRUE);
	$jsondata=(json_decode($jsonres,true));
	if (isset($jsondata['items'][0]['id']))
	{
		$returntext=$jsondata['items'][0]['id'];
	}
	else
	{
		$returntext="";
	}
	return $returntext;
}
function checkWikidata()
{
	$query=urlencode('SELECT ?item ?YouTube ?YouTubeEntity ?snak WHERE {
  {
    ?item p:P2397 ?statement0.
    ?statement0 ps:P2397 ?value.
    BIND("mainsnak" AS ?snak)
    BIND(?statement0 as ?YouTubeEntity)
  }
  UNION
  {
    ?statement1 pq:P2397 ?value.
    ?item ?p1 ?statement1.
    ?prop1 wikibase:claim ?p1.
    BIND("qualifier" AS ?snak)
    BIND(?statement1 as ?YouTubeEntity)
  }
  UNION
  {
    ?ref pr:P2397 ?value.
    ?statement2 prov:wasDerivedFrom ?ref.
    ?item ?p2 ?statement2.
    ?prop2 wikibase:claim ?p2.
    BIND("reference" AS ?snak)
    BIND(?statement2 as ?YouTubeEntity)
  }
  BIND(REGEX(STR(?value), "^(UC([A-Za-z0-9_-]){22})$") AS ?regexresult)
  BIND(IF(?regexresult = "true"^^xsd:boolean, "pass", "fail") AS ?result)
  BIND(?value as ?YouTube)
  SERVICE wikibase:label { bd:serviceParam wikibase:language "nl,en". }
  FILTER(?result = "fail")
}');
	$url="https://query.wikidata.org/bigdata/namespace/wdq/sparql?query=$query&format=json";
	$wdresult=invokeURL($url,TRUE);
	return $wdresult;
}
// Use the mediawiki api and Login
$api = new MediawikiApi( "https://www.wikidata.org/w/api.php" );
$api->login( new ApiUser( $wduser, $wdpass ) );
$dataValueClasses = array(
    'unknown' => 'DataValues\UnknownValue',
    'string' => 'DataValues\StringValue',
);
$services = new WikibaseFactory(
    $api,
    new DataValues\Deserializers\DataValueDeserializer( $dataValueClasses ),
    new DataValues\Serializers\DataValueSerializer()
);
// Get 2 specific services
$getter = $services->newRevisionGetter();
$saver = $services->newRevisionSaver();
$jsonWikidata=checkWikidata();
$dataWikidata=json_decode($jsonWikidata,true);
$data=$dataWikidata['results']['bindings'];
if(count($data)==0) { echo "Geen resultaten"; }
for($i=0;$i<count($data);$i++)
{	
	$id=str_replace('http://www.wikidata.org/entity/','',$data[$i]['item']['value']);
	$snaktype=$data[$i]['snak']['value'];
	if($snaktype!='mainsnak'&&$snaktype!='reference') // Need to build handler for ref and qualifier
	{
		continue;
	}
	$ytid=$data[$i]['YouTube']['value']; //Lets store it in a variable, easier to re-use
	$ytmatch=preg_match("/UC[a-zA-Z0-9_-]{22}/",$ytid,$ytchannel);
	$linkCheck=preg_match("/http(s)?\:\/\/www\.youtube\.com\/(channel\/|user\/|c\/)?/i",$ytid); //Is it an URL?
	if ($linkCheck==0)
	{
		$ytid='http://www.youtube.com/'.$ytid; //Turn it into an URL
	}
	if ($ytmatch!=0) //Channel id already present in link
	{
		$channelid=$ytchannel[0];
	}
	else
	{
	        $ch = curl_init();
	        curl_setopt($ch, CURLOPT_URL, $ytid);
       		curl_setopt($ch, CURLOPT_HEADER, 0);
     		curl_setopt($ch, CURLOPT_RETURNTRANSFER, TRUE);
       		curl_setopt($ch, CURLOPT_POST, FALSE);
       		curl_setopt($ch, CURLOPT_USERAGENT, 'Mbch/0.1');
       		curl_setopt ($ch, CURLOPT_COOKIEFILE, 'cookiefile.tmp');
       		curl_setopt ($ch, CURLOPT_COOKIEJAR, 'cookiefile.tmp');
		curl_setopt($ch,CURLOPT_FAILONERROR,TRUE);
		curl_setopt($ch,CURLOPT_FOLLOWLOCATION,TRUE);
		$ytpage=curl_exec($ch);
		curl_close($ch);
		$channelid='""';
		libxml_use_internal_errors(true); //Otherwise loadHTML will fail on incorrect markup
		if($ytpage!='')
		{
			$doc=new DOMDocument();
			$doc->loadHTML($ytpage);
			$metas=$doc->getElementsByTagName('meta');
			foreach ($metas as $meta)
			{
				if($meta->getAttribute('itemprop')=='channelId') {
					$channelid=$meta->getAttribute('content');
				}
			}
		}
		else
		{
			$channelid='';
		}
		libxml_use_internal_errors(false); //Back to normal state
	}
	$pattern="/Q(\d+)-/i";
	$replace="Q$1\$";
	$guid=preg_replace($pattern,$replace,str_replace('http://www.wikidata.org/entity/statement/','',$data[$i]['YouTubeEntity']['value']));
	if ($snaktype=='mainsnak') {
	if ($channelid!=''&&$channelid!=$data[$i]['YouTube']['value'])
	{
		$editinfo=new Mediawiki\DataModel\EditInfo($summary='Fixing invalid value for [[Property:P2397|P2397]]' );
		$revision=$services->newRevisionGetter()->getFromId($id);
		$item = $revision->getContent()->getData();
		$statementList = $item->getStatements();
		$statement=$statementList->getByPropertyId(\Wikibase\DataModel\Entity\PropertyId::newFromNumber(2397));
		$mainStatement=$statement->getFirstStatementWithGuid($guid);
		$mainStatement->setMainSnak(new \Wikibase\DataModel\Snak\PropertyValueSnak(
			\Wikibase\DataModel\Entity\PropertyId::newFromNumber(2397),
			new \DataValues\StringValue($channelid)));
		$services->newRevisionSaver()->save( $revision,$editinfo);
	}
	elseif($channelid=='')
	{
		$editinfo=new Mediawiki\DataModel\EditInfo($summary='Removing unfixable value from [[Property:P2397|P2397]]');
		$revision=$services->newRevisionGetter()->getFromId($id);
		$item = $revision->getContent()->getData();
                $statementList = $item->getStatements();
                $statement=$statementList->getByPropertyId(\Wikibase\DataModel\Entity\PropertyId::newFromNumber(2397));
                $mainStatement=$statement->getFirstStatementWithGuid($guid);
		$removedStatement=$services->newStatementRemover()->remove($guid,$editinfo);
		$services->newRevisionSaver()->save( $revision,$editinfo);
		$channelid='novalue';
	}
	$qid=preg_replace("/\-([a-zA-Z0-9-])+/i","",str_replace('http://www.wikidata.org/entity/statement/','',$data[$i]['YouTubeEntity']['value']));
	}
	elseif ($snaktype=='reference') {
		if ($channelid!=''&&$channelid!=$data[$i]['YouTube']['value'])
	        {	
			if($id!='Q4115189') {var_dump($id); continue;}
			try {
			$editinfo=new Mediawiki\DataModel\EditInfo($summary='Fixing invalid value for [[Property:P2397|P2397]]' );
	                $revision=$services->newRevisionGetter()->getFromId($id);
	                $item = $revision->getContent()->getData();
			$statement = $item->getStatements()->getFirstStatementWithGuid($guid);
			$referenceList = $statement->getReferences();
			var_dump($statement);
			var_dump($referenceList->isEmpty());
			$oldReference = new Wikibase\DataModel\Reference(array(new \Wikibase\DataModel\Snak\PropertyValueSnak(
			\Wikibase\DataModel\Entity\PropertyId::newFromNumber(2397),
			new \DataValues\StringValue($data[$i]['YouTube']['value']))));
			$oldReferenceHash=$oldReference->getHash();
			$newReference = new Wikibase\DataModel\Reference(array(new \Wikibase\DataModel\Snak\PropertyValueSnak(
                        \Wikibase\DataModel\Entity\PropertyId::newFromNumber(2397),
                        new \DataValues\StringValue($channelid))));
			$newReferenceHash=$newReference->getHash();
			$services->ReferenceSetter->set($newReference,$guid,$oldReference,$editinfo);
			$services->newRevisionSaver()->save( $revision,$editinfo);
			}
			catch (Mediawiki\Api\UsageException $e)
			{
				var_dump($e);
				echo 'Problems Mr. Remko';
			}
			//$reference=$referenceList->getByPropertyId(\Wikibase\DataModel\Entity\PropertyId::newFromNumber(2397));
			//var_dump($reference);
			continue;
			//$statement=$statementList->getByPropertyId(\Wikibase\DataModel\Entity\PropertyId::newFromNumber(2397));
			//$mainStatement=$statement->getFirstStatementWithGuid($guid);
			//if (!empty($mainStatement)) {
			//	var_dump($mainStatement);
			//}
			//else {
			//	var_dump($item);
			//}
		}
	}
	if($snaktype=='mainsnak') { //Temporary while trying to add reference handling
	echo "Updating <a href=\"http://www.wikidata.org/wiki/$qid\">$qid</a> succeeded.<br>\r\n";
	logytc(date("Y-m-d H:i T")."\t$qid\t".$data[$i]['YouTube']['value']."\t$channelid\tSucceeded\r\n");
	}
}
?></p>
<p>Finished updating</p>
<p><a href="index.php" rel="root">Return to the main page</a></p>
</body>
</html>
