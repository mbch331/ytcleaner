<?php
require_once('header.inc');
require_once('../include/accountdata.inc');
if($_SERVER['HTTP_USER_AGENT']=='Weberknecht') {header('HTTP/1.1 404 Page not found'); die();}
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
	curl_setopt($ch, CURLOPT_USERAGENT, 'Mozilla/5.0 (Windows; U; Windows NT 5.1; en-US; rv:1.8.1.9) Gecko/20071025 Mbch/2.0.0.9');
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
	$url="https://query.wikidata.org/bigdata/namespace/wdq/sparql?query=PREFIX+ps%3A+%3Chttp%3A%2F%2Fwww.wikidata.org%2Fprop%2Fstatement%2F%3E%0D%0APREFIX+p%3A+%3Chttp%3A%2F%2Fwww.wikidata.org%2Fprop%2F%3E%0D%0APREFIX+wdt%3A+%3Chttp%3A%2F%2Fwww.wikidata.org%2Fprop%2Fdirect%2F%3E%0D%0A%0D%0ASELECT+%3Fitem+%3FYouTube+%3FYouTubeEntity+WHERE+%7B%0D%0A%09%3Fitem+p%3AP2397+%3FYouTubeEntity+.%0D%0A++++++++++%3FYouTubeEntity+ps%3AP2397+%3FYouTube+.%0D%0A+++++filter(SUBSTR(str(%3FYouTube)%2C1%2C2)!%3D%22UC%22)%0D%0A+++++++++++%7D&format=json";
	$wdresult=invokeURL($url,TRUE);
	return $wdresult;
}
function wdlogin(&$wduser,&$wdpass)
{
	$URL2="https://www.wikidata.org/w/api.php?action=login&format=xml";
	$postdata=array("lgname" => $wduser,"lgpassword" => $wdpass );
	$post=http_build_query($postdata);
	$login1=simplexml_load_string(invokeURL($URL2,TRUE,1,FALSE,$post));
	$expr="/api/login[@result='NeedToken']";
	$login2=$login1->xpath($expr)[0]->attributes()->token;
	$postdata=array("lgname" => $wduser,"lgpassword" => $wdpass,"lgtoken" =>(string) $login2 );
	$post=http_build_query($postdata);
	$login=simplexml_load_string(invokeURL($URL2,TRUE,1,FALSE,$post));
	if((string) $login->xpath("/api/login[@result]")[0]->attributes()->result=="Success")
	{
		return "Succes";
	}
	else
	{
		trigger_error((string) $login->xpath("/api/login[@result]")[0]->attributes()->result);
	}
}
if (wdlogin($wduser,$wdpass)=="Succes")
{
	$jsonWikidata=checkWikidata();
	$dataWikidata=json_decode($jsonWikidata,true);
	$data=$dataWikidata['results']['bindings'];
	if(count($data)==0) { echo "Geen resultaten"; }
	for($i=0;$i<count($data);$i++)
	{	
                $ytvalue=$data[$i]['YouTube']['value'];
                $ytvalue=preg_replace("/http(s)?\:\/\/www\.youtube\.com\/(channel\/|user\/|c\/){0,1}/i",'',$ytvalue);
		if(substr($ytvalue,-1,1)=="/"){$ytvalue=substr($ytvalue,0,-1);}
                if((strlen($ytvalue)==24)&&(substr($ytvalue,0,2)=='UC')) //Valid Channel id
                {
                	$channelid='"'.$ytvalue.'"';
                }
                else
                {
                	$channelid=checkYouTube($ytvalue,$key);
                	$channelid='"'.$channelid.'"';
               	}
		$pattern="/Q(\d+)-/i";
		$replace="Q$1\$";
		$guid=preg_replace($pattern,$replace,str_replace('http://www.wikidata.org/entity/statement/','',$data[$i]['YouTubeEntity']['value']));
		$tokenURL="https://www.wikidata.org/w/api.php?action=query&meta=tokens&format=json";
		$jsonresult=invokeURL($tokenURL,TRUE);
		$tokenarray=json_decode($jsonresult,true);
		$token=$tokenarray['query']['tokens']['csrftoken'];
		$URL2="https://www.wikidata.org/w/api.php?action=wbsetclaimvalue&format=json";
		$postdata=array("claim"=>$guid,"value"=>$channelid,"summary"=>"Fixing invalid value for P2397","token"=>$token);
		if ($channelid!='""')
		{
			$postdata['snaktype']='value';
			$updateresult=invokeURL($URL2,TRUE,1,FALSE,http_build_query($postdata));
		}
		else
		{
			$postdata['snaktype']='novalue';
			$postdata['snakvalue']=' ';
			$updateresult=invokeURL($URL2,TRUE,1,FALSE,http_build_query($postdata));
			$channelid="novalue"; //Change value for logging
		}
		$parseupdate=json_decode($updateresult);
		$qid=preg_replace("/\-([a-zA-Z0-9-])+/i","",str_replace('http://www.wikidata.org/entity/statement/','',$data[$i]['YouTubeEntity']['value']));
		if (isset($parseupdate->error))
		{
			echo "Updating <a href=\"http://www.wikidata.org/wiki/$qid\">$qid</a> failed: ".$parseupdate->error->info."<br>\r\n";
			logytc(date("Y-m-d H:i T")."\t$qid\t".$data[$i]['YouTube']['value']."\t$channelid\tFailed:".$parseupdate->error->code."\r\n");
		}
		else
		{	
			echo "Updating <a href=\"http://www.wikidata.org/wiki/$qid\">$qid</a> succeeded.<br>\r\n";
			logytc(date("Y-m-d H:i T")."\t$qid\t".$data[$i]['YouTube']['value']."\t$channelid\tSucceeded\r\n");
		}
		
	}
}
else
{
	trigger_error("Login failed");
}
?></p>
<p><a href="index.php" rel="root">Return to the main page</a></p>
</body>
</html>
