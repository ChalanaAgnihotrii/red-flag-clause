/** Calls the ClauseAI web API. The address and key live in the Named Credential, never in code. */
public with sharing class ReviewClient {
    public class Risk {
        @AuraEnabled public String term;
        @AuraEnabled public String label;
        @AuraEnabled public String rating;
        @AuraEnabled public String why;
        @AuraEnabled public String ask;
        @AuraEnabled public Boolean needs_a_person;
        @AuraEnabled public String quote;
    }

    public class Review {
        @AuraEnabled public String id;
        @AuraEnabled public String status;
        @AuraEnabled public List<Risk> risks;
        @AuraEnabled public List<String> unclear;
        @AuraEnabled public List<String> needs_a_person;
        @AuraEnabled public String notice;
        @AuraEnabled public String draft;
        @AuraEnabled public String draft_id;
        @AuraEnabled public String draft_note;
    }

    public static Review start(String sampleId, String brand, String creator) {
        return send('POST', '/reviews', new Map<String, Object>{
            'sample_id' => sampleId, 'brand' => brand, 'creator' => creator
        });
    }

    public static Review get(String reviewId) {
        return send('GET', path(reviewId), null);
    }

    public static Review decide(String reviewId, String decision, String draftId, String feedback) {
        return send('POST', path(reviewId) + '/decision', new Map<String, Object>{
            'decision' => decision, 'draft_id' => draftId, 'feedback' => feedback == null ? '' : feedback
        });
    }

    public static Review retry(String reviewId) {
        return send('POST', path(reviewId) + '/retry', null);
    }

    /** An error whose message the screen may show. Without setMessage, Apex tests see a generic text. */
    public static AuraHandledException failure(String message) {
        AuraHandledException error = new AuraHandledException(message);
        error.setMessage(message);
        return error;
    }

    private static String path(String reviewId) {
        return '/reviews/' + EncodingUtil.urlEncode(reviewId, 'UTF-8');
    }

    private static Review send(String method, String path, Map<String, Object> body) {
        HttpRequest request = new HttpRequest();
        request.setEndpoint('callout:ClauseAI' + path);
        request.setMethod(method);
        request.setTimeout(30000);
        if (body != null) {
            request.setHeader('Content-Type', 'application/json');
            request.setBody(JSON.serialize(body));
        }
        HttpResponse response;
        try {
            response = new Http().send(request);
        } catch (System.CalloutException error) {
            throw failure('ClauseAI could not be reached. Try again in a minute.');
        }
        if (response.getStatusCode() == 409) {
            throw failure('The review has moved on. Refresh and read the latest draft.');
        }
        if (response.getStatusCode() >= 300) {
            throw failure('ClauseAI answered with error ' + response.getStatusCode() + '.');
        }
        return (Review) JSON.deserialize(response.getBody(), Review.class);
    }
}
