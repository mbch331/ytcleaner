<?php
include_once('errorhandle.php');
setlocale(LC_ALL,'nl_NL'); 
date_default_timezone_set('Europe/Amsterdam');
require_once('../include/accountdata.inc');
function checkYouTube($userid,&$key)
{
	$url="https://www.googleapis.com/youtube/v3/channels?part=id&forUsername=$userid&fields=items%2Fid&key=$key";
	$ch = curl_init();
	curl_setopt($ch, CURLOPT_URL, $url);
	curl_setopt($ch, CURLOPT_HEADER, 0);
	curl_setopt($ch, CURLOPT_RETURNTRANSFER, TRUE);
	$jsontext=curl_exec($ch);
	curl_close($ch);
	$jsondata=(json_decode($jsontext,true));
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
	$url="https://query.wikidata.org/bigdata/namespace/wdq/sparql?query=PREFIX+p%3A+%3Chttp%3A%2F%2Fwww.wikidata.org%2Fprop%2F%3E%0D%0APREFIX+wdt%3A+%3Chttp%3A%2F%2Fwww.wikidata.org%2Fprop%2Fdirect%2F%3E%0D%0A%0D%0ASELECT+%3Fitem+%3FYouTube+%3FYouTubeEntity+WHERE+%7B%0D%0A%09%3Fitem+wdt%3AP2397+%3FYouTube+.%0D%0A++++%3Fitem+p%3AP2397+%3FYouTubeEntity+.%0D%0A++++filter(SUBSTR(str(%3FYouTube)%2C1%2C2)!%3D%22UC%22)%0D%0A+++++++++++%7D&format=json";
	$ch = curl_init();
	curl_setopt($ch, CURLOPT_URL, $url);
	curl_setopt($ch, CURLOPT_HEADER, 0);
	curl_setopt($ch, CURLOPT_RETURNTRANSFER, TRUE);
	$jsontext=curl_exec($ch);
	curl_close($ch);
	return $jsontext;
}
function wdlogin(&$wduser,&$wdpass)
{
	$URL2="https://www.wikidata.org/w/index.php?title=Special:UserLogin&amp;action=submitlogin&amp;type=login";
	$postdata=array("wpName" => $wduser,"wdPassword" => $wdpass, "wpRemember"=>"false", "wpLoginAttempt"=>"Log in","wpLoginToken"=>"cc71486beb864c825b59934a8011a78d","wpForceHttps"=>1,"wpFromhttp");
	$ch=curl_init();
	curl_setopt($ch, CURLOPT_URL, $URL2);
	curl_setopt($ch, CURLOPT_HEADER, false);
	curl_setopt($ch, CURLOPT_POST, 1);
	$post=http_build_query($postdata);
	curl_setopt($ch, CURLOPT_POSTFIELDS, $post);
	$result=curl_exec($ch);
	if(!$result)
	{
		trigger_error(curl_error($ch));
	}
	curl_close($ch);
}
wdlogin($wduser,$wdpass);
$jsonWikidata=checkWikidata();
$dataWikidata=json_decode($jsonWikidata,true);
$data=$dataWikidata['results']['bindings'];
for($i=0;$i<count($data);$i++)
{
	echo $data[$i]['YouTube']['value']."\r\n";
	$channelid=checkYouTube($data[$i]['YouTube']['value'],$key);
	echo "cid:";
	var_dump($channelid);
	echo "\r\ndiv:";
	var_dump($data[$i]['item']['value']);
	$pattern="/Q(\d+)-/i";
	$replace="Q$1\$";
	$guid=preg_replace($pattern,$replace,str_replace('http://www.wikidata.org/entity/statement/','',$data[$i]['YouTubeEntity']['value']));
	$tokenURL="https://www.wikidata.org/w/api.php?action=query&meta=tokens&format=json";
	$ch = curl_init();
	curl_setopt($ch, CURLOPT_URL, $tokenURL);
	curl_setopt($ch, CURLOPT_HEADER, false);
	curl_setopt($ch, CURLOPT_RETURNTRANSFER, TRUE);
	$jsontext=curl_exec($ch);
	curl_close($ch);
	$tokenarray=json_decode($jsontext,true);
	$token=$tokenarray['query']['tokens']['csrftoken'];
	echo "\r\ntoken:";
	var_dump($token);
	$URL2="/w/api.php?action=wbsetclaimvalue&format=json";
	$postdata=array("claim"=>$guid,"value"=>$channelid,"summary"=>"Fixing invalid value for P2397","token"=>$token);
	$ch=curl_init();
	curl_setopt($ch, CURLOPT_URL, $URL2);
	curl_setopt($ch, CURLOPT_HEADER, false);
	curl_setopt($ch, CURLOPT_POST, 1);
	curl_setopt($ch, CURLOPT_POSTFIELDS, http_build_query($postdata));
	//curl_exec($ch);
}
?>
