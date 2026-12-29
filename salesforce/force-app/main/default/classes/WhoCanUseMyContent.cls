/**
 * Answers "Which brands can still use my photos in March?". Works as an Agentforce action and in any Flow.
 * The answer comes from saved records, so the agent has nothing to guess.
 */
public with sharing class WhoCanUseMyContent {
    public class Request {
        @InvocableVariable(label='From' description='First day to check, for example 2027-03-01' required=true)
        public Date fromDay;
        @InvocableVariable(label='Until' description='Last day to check. Leave empty to check one day.')
        public Date untilDay;
    }

    public class Answer {
        @InvocableVariable(label='Answer' description='Brands that may use the content, with channels and end dates')
        public String text;
    }

    @InvocableMethod(
        label='Find Brands That Can Use My Content'
        description='Lists the brands whose usage rights cover the given days, with channels, end dates and paid ads.'
    )
    public static List<Answer> find(List<Request> requests) {
        // One query for all requests, so a Flow that sends many does not hit the query limit.
        List<Usage_Right__c> rights = [
            SELECT Brand_Deal__r.Brand__c, Channels__c, Starts_On__c, Ends_On__c, Paid_Ads__c
            FROM Usage_Right__c WITH USER_MODE ORDER BY Ends_On__c NULLS LAST LIMIT 2000
        ];
        List<Answer> answers = new List<Answer>();
        for (Request request : requests) {
            answers.add(answer(request, rights));
        }
        return answers;
    }

    private static Answer answer(Request request, List<Usage_Right__c> rights) {
        Date first = request.fromDay;
        Date last = request.untilDay == null || request.untilDay < first ? first : request.untilDay;
        List<String> lines = new List<String>();
        for (Usage_Right__c right : rights) {
            Boolean started = right.Starts_On__c == null || right.Starts_On__c <= last;
            Boolean ended = right.Ends_On__c != null && right.Ends_On__c < first;
            if (started && !ended) {
                lines.add(
                    right.Brand_Deal__r.Brand__c + ': ' +
                    (String.isBlank(right.Channels__c) ? 'channels not recorded' : right.Channels__c) +
                    (right.Ends_On__c == null ? ', no end date recorded' : ', until ' + String.valueOf(right.Ends_On__c)) +
                    (right.Paid_Ads__c ? ', paid ads allowed' : '')
                );
            }
        }
        Answer answer = new Answer();
        answer.text = lines.isEmpty() ? 'No recorded usage rights cover these days.' : String.join(lines, '\n');
        return answer;
    }
}
